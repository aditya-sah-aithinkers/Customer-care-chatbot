# Code Generation Plan: u4-context-and-resilience

## Summary

- Builds:
  - a bounded Policy agent history: 50 messages, with tool-call units kept whole;
  - tool results cut at 4,000 characters with a marker;
  - a payload that always fits the budget;
  - a fact-keeping rolling summary capped at 2,000 characters;
  - session rebuild from `chat_turns` after a restart, using the summary only, at most once per id;
  - 24-hour expiry;
  - a coded 404 `SESSION_NOT_FOUND`, and a 503 when the stored turns cannot be read;
  - logging for every exception that is swallowed today.
- Touches:
  - backend code: `backend/agent/context_manager.py`, `backend/agent/policy_agent.py`, `backend/agent/orchestrator.py`, `backend/app/services/session_store.py`, `backend/app/api/chat.py`, `backend/app/api/tools.py`, `backend/app/config.py`, `backend/app/schemas.py`;
  - docs: `docs/api-contract.md`, `docs/ai-dlc/work-plan.md`;
  - new tests: `backend/tests/test_context_bounds.py`, `test_session_rebuild.py`, `test_chat_sessions.py`, `test_swallowed_errors.py`;
  - changed tests: `tests/test_context_manager.py`.
- Tests: about 40 new pytest tests:
  - unit tests on the context manager;
  - data-access tests against `shop_test`;
  - API tests with the FastAPI test client and the scripted LLM;
  - a restart end-to-end test through the full chat pipeline.

All paths are under `support-agent/` unless they start with `aidlc/`.
- No database table, column or index changes, and no new dependency.
- Not changed: the Triage -> Policy -> Checker sequence, every MCP tool's inputs and outputs, and the SSE event shapes.
- The only API change is the coded 404 body and the rebuild 503. Both are written to `docs/api-contract.md` and `schemas.py` first (Step 3).
- Frontend handling of `SESSION_NOT_FOUND` belongs to u6.
- Everything is built TDD (Red -> Green -> Refactor) with the test-driven-development skill. Every unexpected failure goes through systematic debugging.
- `agent/` stays independent of `app/`.

Traceability:
- From `functional-design/rules.md` and `functional-spec.md`: FR5.5 (BR4.1-BR4.3), FR6.1 (BR1.1-BR1.3), FR6.2 (BR2.1, BR2.2), FR6.3 (BR3.1-BR3.7).
- From `nfr-requirements/`: NFR1.1, NFR1.2, NFR5.1-NFR5.5, NFR6.1-NFR6.11, NFR9.1-NFR9.9.

Every `except` site in the changed files, and what this unit does with it (BR4.1):

| Site | Today | After |
|---|---|---|
| `session_store.persist_turn_best_effort` `except Exception: pass` | silent | `component=session_store event=persist_failed` (BR4.2) |
| `session_store` missing `chat_turns` table early return | silent | `event=turns_table_missing`, once per process |
| `policy_agent._emit` `except Exception: pass` | silent | `component=policy_agent event=observer_failed` (BR4.3) |
| `orchestrator._emit` `except Exception: pass` | silent | `component=orchestrator event=observer_failed` (BR4.3) |
| `app/api/tools.py` tool listing `except Exception` | silent, marks server down | `component=tool_console event=list_tools_failed server=<name>`, still down |
| `app/api/chat.py` `work()` `except Exception` | sends `error` event | unchanged event; also `component=chat event=turn_failed` logged |
| `app/api/chat.py` `except LLMError` (x2), `except TimeoutError` | handled, visible | unchanged |
| `policy_agent._run_tool` `except ValueError`, `_run` `except LLMError` | handled, visible | unchanged |

Other files' `except` sites are outside this unit's files and already log or surface their error:
- `mcp_tools.py` records the error per server;
- `mcp_manager.py` records errors in `server_errors` or results;
- `health.py` returns "down" without showing the reason, by design (u1);
- `scenarios.py` returns false.
These are left as they are and named in `code-summary.md`.

Known limit, not changed (it would change the Checker): after a rebuild, the earlier tool results are gone. A follow-up reply that repeats an earlier figure is checked against this turn's tools, plus the seeded customer messages (Step 6). If the Checker turns such replies down in the end-to-end test, the plan stops and asks the person, as the Triage -> Policy -> Checker rule requires.

## Steps

### Step 1: Brownfield baseline (no code change)
- [x] Start the database: `docker compose -f support-agent/docker-compose.yml up -d --wait db`.
- [x] Run the backend suite and record totals in `code-summary.md`: `cd support-agent/backend && ../.venv/Scripts/python -m pytest -q -p no:warnings`.

### Step 2: Test runner ready
- [x] Confirm the unit-scoped command in `unit-test-instructions.md` runs. It collects the existing `tests/test_context_manager.py`.
- [x] Add test helpers in `backend/tests/session_helpers.py`:
  - a `FakeClock` for expiry;
  - `insert_turns(conn, session_id, email, turns, created_at)` against `shop_test`;
  - a fixture that deletes the test's `chat_turns` rows afterwards.

### Step 3: Contract first (API docs and schema)
- [x] `docs/api-contract.md`, under `POST /api/chat/stream`:
  - 404 `{ detail: { code: "SESSION_NOT_FOUND", message } }` for an unknown, expired (24 h) or ambiguous session id, before streaming;
  - 503 `{ detail: "Chat history is unavailable right now. Try again shortly." }` when stored turns cannot be read;
  - a session id still valid after a backend restart.
- [x] `backend/app/schemas.py`:
  - a `SessionNotFoundDetail` model (`code: Literal["SESSION_NOT_FOUND"]`, `message: str`);
  - constants `SESSION_NOT_FOUND_MESSAGE` and `HISTORY_UNAVAILABLE_MESSAGE`.

### Step 4: Context bounds and summary (business logic; `agent/context_manager.py`)
- [x] **Red:** `backend/tests/test_context_bounds.py`:
  - a 20,000-character tool result is cut to 4,000 characters plus `[truncated: 16000 more characters]`; a 4,000-character result is unchanged (BR1.2, NFR6.3);
  - `trim_history` on 60 user/assistant/tool-call turns leaves at most 50 messages besides the system prompt (BR1.1, NFR6.2);
  - every remaining `tool` message directly follows its `assistant` tool-call message with a matching id (NFR9.4);
  - evicted units are in the summary;
  - one tool-call unit of 55 messages is kept whole (BR1.1);
  - `fit_messages` on a large history returns at most `max_chars` (NFR6.1). Eviction removes units from the history too (BR1.3);
  - a newest unit alone over budget has its tool results cut to 200 characters, then its oldest results replaced by `[result omitted to fit the context budget]`, until it fits (BR1.3);
  - folding `issue_refund` / `issue_store_credit` / `create_escalation` / `get_refund_status` / `get_ticket_status` results puts order, amount, outcome and id in the summary (BR2.1);
  - FR6.2 example: E10042, 25.00, the refund outcome and the ticket appear in the summary;
  - text facts: an order ID, `$25.00` and `25.00`, "ticket 7", "escalation 12" and `T-7` are kept from plain text (BR2.1);
  - facts carry over two successive folds (BR2.1);
  - a summary over the 2,000-character cap drops notes first, then plain amounts and order IDs, then the oldest refund, credit and ticket facts, with "N earlier facts omitted"; result at most 2,000 characters (BR2.2);
  - `fold_turns(stored_turns)` builds a summary from user/assistant text pairs (BR3.4);
  - `budget_from_env()` refuses `MAX_CONTEXT_CHARS` below 8,000 with a clear message and returns 28,000 by default (NFR6.11);
  - eviction logs `component=context event=evicted` at debug level (NFR9.8).
  Run it and record the failing output.
- [x] **Green:** in `agent/context_manager.py`:
  - `truncate_tool_result`;
  - `ContextManager.trim_history(messages)`, which mutates and returns the list with `max_messages=50`;
  - eviction into the summary inside `fit_messages`, which returns the payload and trims `messages`;
  - a `SummaryFacts` dataclass with `fold_units`, `fold_turns` and `render(cap=2000)`;
  - `budget_from_env`.
  - The existing unit grouping is kept.
- [x] **Refactor:** move fact extraction to `agent/summary_facts.py` if `context_manager.py` passes 180 lines. Keep `tests/test_context_manager.py` passing, updating only the summary text it asserts if the rendering changed. Suite green.

### Step 5: Policy agent wiring (`agent/policy_agent.py`)
- [x] **Red:** in `test_context_bounds.py`, run a `PolicyAgent` with the scripted LLM through 60 turns that each call a tool and reply:
  - after every turn, `agent.messages` holds at most 51 messages (system + 50);
  - every payload the scripted LLM received fitted the budget, and no tool result was orphaned (FR6.1 both criteria, NFR6.1);
  - `PolicyAgent(..., summary="...")` puts that text in its first payload.
- [x] **Green:**
  - tool results go through `truncate_tool_result` before they are appended;
  - `trim_history` runs after each append;
  - a new optional `summary` argument seeds `context_manager`;
  - `budget_from_env()` replaces the inline `int(os.getenv(...))`.

### Step 6: Orchestrator seeding (`agent/orchestrator.py`)
- [x] **Red:** in `test_session_rebuild.py`, `SupportOrchestrator(..., summary=..., past_messages=[...])` passes the summary to its `PolicyAgent` and starts `past_messages` with the last 10 stored customer messages. The checker therefore sees what the customer said before the restart, as in a live session. The Triage -> Policy -> Checker sequence is unchanged.
- [x] **Green:** two optional constructor arguments, defaulting to today's behaviour.

### Step 7: Session store rebuild, expiry and logging (data access; `app/services/session_store.py`)
- [x] **Red:** `backend/tests/test_session_rebuild.py` against `shop_test`:
  - `load_turns` returns stored turns in `turn_id` order with one query (NFR6.4);
  - `get_or_rebuild` for an id in memory returns it;
  - for an id with stored turns from one email less than 24 h old, it returns a session with `origin="rebuilt"`, that email, `used` = now, and a summary built from all turns (BR3.1, BR3.4);
  - 250 stored turns give a summary of at most 2,000 characters that keeps the refund and ticket facts. The time is printed as a measurement (NFR6.4);
  - an unknown id, a last turn 25 h old (FakeClock), and two emails each give `SessionNotFound` with reason `unknown`, `expired` or `mixed_emails`. The reason is logged as `event=session_not_found` and never shown (BR3.2, BR3.3, NFR9.7);
  - an in-memory session idle for 25 h is refused and dropped (BR3.2);
  - two concurrent `get_or_rebuild` calls for one id load once and return the same session object. Two different ids rebuild in parallel: a slow loader for one does not block the other (BR3.6, NFR6.6);
  - a loader that raises gives `HistoryUnavailable`, logs `event=rebuild_failed`, and keeps nothing in memory (BR3.7, NFR9.5);
  - a rebuild logs `event=rebuilt session=<first 8> turns=<n>`;
  - no captured log line contains a full session id (NFR5.1);
  - `persist_turn_best_effort` with a failing connection logs `component=session_store event=persist_failed error=<Type: message>` and returns normally (BR4.2, NFR9.2);
  - with the table missing, it logs `event=turns_table_missing` once across two calls (BR4.1).
- [x] **Green:**
  - `load_turns(db_connect_fn, session_id)`;
  - `SessionStore.get_or_rebuild(session_id, load_turns_fn, now=time.time)`, with a per-id in-flight lock dict guarded by a short mutex;
  - `SessionNotFound(reason)` and `HistoryUnavailable` exceptions;
  - expiry of 24 h (`SESSION_TTL_SECONDS`);
  - the logging lines above;
  - bound parameters only (NFR5.4).
- [x] **Refactor:** keep `session_store.py` under 180 lines; move `load_turns` to `app/services/chat_turns.py` if needed.

### Step 8: Chat route and tool console (API; `app/api/chat.py`, `app/api/tools.py`)
- [x] **Red:** `backend/tests/test_chat_sessions.py`, with the FastAPI test client, the scripted LLM and `shop_test`:
  - restart end to end (FR6.3 first criterion):
    1. start a chat and send "refund order E10042" (scripted refund of 25.00, ticket opened);
    2. clear the session store (simulated restart);
    3. send "is my refund done?";
    4. the stream answers with a `reply`, and the scripted LLM's first payload holds a summary with E10042 and 25.00 (NFR9.1);
  - unknown id, expired id and mixed-email id each get HTTP 404 with the identical body `{detail: {code: "SESSION_NOT_FOUND", message: "This conversation has ended. Start a new one."}}` (FR6.3 second criterion, BR3.5, NFR5.3);
  - a failing turn loader gives 503 with the history-unavailable text (BR3.7);
  - an observer (`queue.put`) that raises during a turn still gives a final reply, and logs `component=orchestrator` or `component=policy_agent` `event=observer_failed` (FR5.5 criterion, BR4.3, NFR9.3);
  - a failing turn save still delivers the reply and logs `persist_failed` (BR4.2);
  - an agent exception logs `component=chat event=turn_failed` and still sends the `error` event.
  `backend/tests/test_swallowed_errors.py`: a tool console listing where one server raises logs `component=tool_console event=list_tools_failed server=<name>` and shows that server down. The others are listed (BR4.1).
- [x] **Green:**
  - `chat_stream` calls `session_store.get_or_rebuild` and maps the exceptions to 404/503;
  - it builds the orchestrator with the rebuilt summary and past messages;
  - the log lines are added;
  - `tools.py` logs;
  - `_emit` in the policy agent and orchestrator logs `<Type>: <message>`.
- [x] **Refactor:** `chat.py` stays under 180 lines. Move session resolution into `app/services/session_store.py` if it grows.

### Step 9: Configuration (`app/config.py`)
- [x] **Red:** in `test_context_bounds.py`, importing the app config with `MAX_CONTEXT_CHARS=5000` raises a config error naming the variable and the 8,000 minimum (NFR6.11).
- [x] **Green:** `app/config.py` calls `budget_from_env()` at start-up.

### Step 10: Docs and traceability
- [x] `docs/ai-dlc/work-plan.md`: mark #14, #15 and #22 (logging part) in progress, with the tests named.
- [x] Update the issue -> change -> test checklist rows for #14, #15 and #22.
- [x] Write `code-summary.md`, `source-manifest.json` (explicit file paths only) and `traceability.json`.

### Step 11: Unit run and full check
- [x] Run the unit-scoped command green.
- [x] Run `COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full` green and record the diff-coverage figure (80% floor on changed lines).

### Step 12: Reset clears stored chat history (person's decision 2026-12-07)
The person's words: "when it hits reset in the ui then everything to be reset even chat history so delete that history".
- [x] Contract first: `docs/api-contract.md` says, under `POST /api/reset`, that Reset deletes all stored chat turns, so old session ids then get 404 `SESSION_NOT_FOUND`. Under `POST /api/chat/stream` it notes that an empty message gets 400 before the session lookup. `chats_ended` and the other response fields are unchanged, so `schemas.py` needs no change.
- [x] **Red:** in `backend/tests/test_chat_sessions.py` (so the unit-scoped command runs them; `test_reset.py` keeps its u3 tests):
  - after Reset, `chat_turns` has no rows;
  - the next message on an old session id gets 404 `SESSION_NOT_FOUND` and is not rebuilt;
  - if deleting the turns fails, Reset answers HTTP 500 `Reset failed at step chat_history` and logs `component=reset event=step_failed step=chat_history`;
  - a missing `chat_turns` table is skipped with no error;
  - the knowledge base is still untouched (u3 rule).
- [x] **Green:** in `backend/app/api/admin.py`, a named step `chat_history` runs after seed and migrations. It runs a bound `DELETE FROM chat_turns` and skips a missing table.
- [x] **Red:** `summary_facts.render` keeps the "N earlier facts omitted" line and stays within the cap when a single fact is longer than the cap (`backend/tests/test_context_bounds.py`).
- [x] **Green:** render shortens that one fact instead of cutting the whole text.
- [x] `docs/ai-dlc/architecture.md` "Session persistence" line: rebuild from `chat_turns`, 24-hour expiry, and Reset clears it.
- [x] Run the unit-scoped command and `COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full` green; update `code-summary.md`, `source-manifest.json`, `traceability.json` and `memory.md`.

## Testing Contract

```json
{
  "version": 1,
  "methodology": "tdd",
  "source": "team",
  "ordering": "For every behaviour change or bug fix, in backend and frontend alike, we write a failing test that shows the problem, run it and see it fail, write the smallest code that makes it pass, then refactor with the suite green.",
  "scope": "classic",
  "test_strategy": "standard",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "- **Methodology**: tdd\n- **Methodology evidence**: We require the superpowers test-driven-development skill during Code Generation and systematic debugging (reproduce with a failing test first) for any bug. The backend already has a 10-module pytest suite with scripted-LLM, concurrency and RAG tests (code-quality-assessment); for the frontend we add Vitest and React Testing Library and build new UI components test-first (Q5).\n- **Ordering**: For every behaviour change or bug fix, in backend and frontend alike, we write a failing test that shows the problem, run it and see it fail, write the smallest code that makes it pass, then refactor with the suite green.\n- Coverage: 80% line coverage is enforced on new and changed code (Q6), measured with `pytest-cov` for the backend and Vitest coverage for the frontend, and checked by the local check script before every squash-merge and again in CI.\n- Frontend test tooling: Vitest + React Testing Library, added before any frontend behaviour change (Q5).\n- Brownfield baseline: before changing code we run the existing backend suite (`pytest -q`, needs Postgres) and the frontend `npm run typecheck` + `npm run build`, and record the result.\n- Every mentor issue has at least one test (or, where a test is not meaningful, such as documentation, a recorded verification step) named in the issue -> change -> test checklist.\n- Each test file covers the happy path and at least two error or edge cases.\n- We keep `tests/test_rag.py::test_retrieval_works_after_source_files_removed` passing and strengthen it so it really removes the source files and checks an agent answer (code-quality-assessment M16/TD6).\n- Retrieval changes also run `rag/eval_retrieval.py --verbose` (`support-agent/AGENTS.md`).\n- Coverage floors and quality targets are never weakened to make a step pass."
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "tdd",
    "runner_step": "Verify the existing test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Verify the existing test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - Red: write the failing tests and record the failing command output.",
      "Data model / database behavior - Green: implement only enough behavior to pass.",
      "Data model / database behavior - Refactor: improve the implementation while tests stay green.",
      "Repository / data access - Red: write the failing tests and record the failing command output.",
      "Repository / data access - Green: implement only enough behavior to pass.",
      "Repository / data access - Refactor: improve the implementation while tests stay green.",
      "Business logic - Red: write the failing tests and record the failing command output.",
      "Business logic - Green: implement only enough behavior to pass.",
      "Business logic - Refactor: improve the implementation while tests stay green.",
      "API / endpoint - Red: write the failing tests and record the failing command output.",
      "API / endpoint - Green: implement only enough behavior to pass.",
      "API / endpoint - Refactor: improve the implementation while tests stay green.",
      "Frontend behavior - Red: write the failing tests and record the failing command output.",
      "Frontend behavior - Green: implement only enough behavior to pass.",
      "Frontend behavior - Refactor: improve the implementation while tests stay green.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:c4a0f0dfd658f20e39dbaaad4a2064c9a8a4e96ea6e5dd08e49497581c9ddaca",
  "contract_sha256": "sha256:535ca86e51645c636eb8ce0776a9ba4f2dcd0d903558eeedde238c95156ab58f"
}
```

Layers that do not apply:
- Data model / database behaviour: no schema change; `chat_turns` is read as it is.
- Frontend behaviour: the UI handling of `SESSION_NOT_FOUND` is u6.

Business logic is Steps 4-6, data access is Step 7, the API is Step 8, and configuration is Step 9.
