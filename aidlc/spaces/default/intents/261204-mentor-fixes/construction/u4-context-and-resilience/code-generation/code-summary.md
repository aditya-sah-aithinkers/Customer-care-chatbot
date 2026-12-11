# Code Summary: u4-context-and-resilience

All paths are under `support-agent/` unless they start with `aidlc/`. Built TDD (Red, Green, Refactor) per the Testing Contract; each Red run's failing output is recorded below.

## Baseline (Step 1)

- Database: `docker compose -f support-agent/docker-compose.yml up -d --wait db` (healthy).
- Backend suite before any change: `cd support-agent/backend && ../.venv/Scripts/python -m pytest -q -p no:warnings` -> **272 passed, 0 failed** (exit 0).
- Unit-scoped command collected the existing `tests/test_context_manager.py`: 2 passed (Step 2).

## What changed, per step

| Step | Change | Files |
|---|---|---|
| 2 | Test helpers: `FakeClock`, `insert_turns`, `session_ids` fixture (deletes its `chat_turns` rows), registered in `conftest.py` with one import line | `backend/tests/session_helpers.py`, `backend/tests/conftest.py` |
| 3 | Contract first: 404 `SESSION_NOT_FOUND` body, 503 history-unavailable body, session id valid after restart; `SessionNotFoundDetail`, `SESSION_NOT_FOUND_MESSAGE`, `HISTORY_UNAVAILABLE_MESSAGE` | `docs/api-contract.md`, `backend/app/schemas.py` |
| 4 | `truncate_tool_result` (4,000 + `[truncated: N more characters]`), `ContextManager.trim_history` (50 messages, whole units), eviction inside `fit_messages` also trims the history, newest unit shrunk to 200-character results then `[result omitted to fit the context budget]`, `SummaryFacts` (`fold_units`, `fold_turns`, `render(cap=2000)`), `budget_from_env` (default 28,000, below 8,000 refused), debug line `component=context event=evicted` | `backend/agent/context_manager.py`, `backend/agent/summary_facts.py` |
| 5 | Policy agent: tool results through `truncate_tool_result`, `trim_history` after every append (`_add`), optional `summary` argument, `budget_from_env()` | `backend/agent/policy_agent.py` |
| 6 | Orchestrator: optional `summary` and `past_messages` (last 10), defaults unchanged | `backend/agent/orchestrator.py` |
| 7 | `load_turns` (one bound, indexed query; no table = no turns), `SessionStore.get_or_rebuild` (per-id in-flight lock behind a short `threading.Lock`, 24 h expiry, one email, summary-only rebuild, `origin`), `SessionNotFound(reason)`, `HistoryUnavailable`, log lines `rebuilt`, `session_not_found`, `rebuild_failed`, `persist_failed`, `turns_table_missing` (once) | `backend/app/services/chat_turns.py`, `backend/app/services/session_store.py` |
| 8 | Chat route calls `get_or_rebuild`, maps to 404/503 before streaming, seeds the orchestrator, logs `component=chat event=turn_failed`; tool console logs `list_tools_failed`; both `_emit` observers log `observer_failed` | `backend/app/api/chat.py`, `backend/app/api/tools.py`, `backend/agent/policy_agent.py`, `backend/agent/orchestrator.py` |
| 9 | `app/config.py` computes `MAX_CONTEXT_CHARS` with `budget_from_env()`, so a budget below 8,000 stops start-up | `backend/app/config.py` |
| 10 | Rows for #14, #15 (part) and #22 (logging part) | `docs/ai-dlc/work-plan.md` |

Fixed boundaries held: the Triage -> Policy -> Checker sequence and the Checker's logic, every MCP tool's inputs and outputs, and the SSE event shapes are unchanged. `agent/` imports nothing from `app/`; `app/main.py` is untouched; multi-turn history still goes through `ContextManager.fit_messages`.

## Red runs (failing output before Green)

- Step 4: `tests/test_context_bounds.py` -> `ImportError: cannot import name 'OMITTED_RESULT' from 'agent.context_manager'`.
- Step 5: `AssertionError: assert 53 <= 51` (history unbounded); `TypeError: PolicyAgent.__init__() got an unexpected keyword argument 'summary'`; `Failed: DID NOT RAISE ContextConfigError`.
- Step 6: `TypeError: SupportOrchestrator.__init__() got an unexpected keyword argument 'summary'` (2 tests; the "no seed" regression guard passed as expected).
- Step 7: `ModuleNotFoundError: No module named 'app.services.chat_turns'`.
- Step 8: 6 failed: restart got `404 == 200`; 404 body was `{'detail': 'Chat session expired. Start a new conversation.'}`; `app.api.chat has no attribute 'load_turns'`; no `component=chat` line; no `observer_failed` line; no `list_tools_failed` line. (The turn-save test already passed after Step 7.)
- Debugging during Step 8: the restart summary missed "Your ticket is 7". Root cause: the ticket pattern needed the number right after "ticket". Red: `test_ticket_phrasings_the_agent_uses_are_kept` -> `assert 'Ticket 7' in '[Earlier conversation summary]\nTicket 10'`; fixed by accepting `is`/`:` as the checker's pattern does.
- Step 9: `test_app_config_refuses_a_too_small_budget_at_start_up` -> `assert 0 != 0` (config imported with 5000).

## Tests

| File | Tests | Covers |
|---|---|---|
| `backend/tests/test_context_bounds.py` (new) | 24 | BR1.1-BR1.3, BR2.1, BR2.2 (including one fact longer than the cap), NFR6.1-NFR6.3, NFR6.11, NFR9.4, NFR9.8; 60-turn PolicyAgent run |
| `backend/tests/test_session_rebuild.py` (new) | 18 (16 functions, one with 3 cases) | Step 6 seeding; BR3.1-BR3.4, BR3.6, BR3.7, BR4.1, BR4.2; NFR5.1, NFR5.4, NFR6.4, NFR6.6, NFR9.2, NFR9.5, NFR9.7 |
| `backend/tests/test_chat_sessions.py` (new) | 9 | FR6.3 restart end to end, identical 404s, 503, turn-save failure, `turn_failed`, raising observer; Step 12: Reset deletes all chat history and old sessions get 404, a failing delete names step `chat_history`, a missing table is skipped |
| `backend/tests/test_swallowed_errors.py` (new) | 3 | Tool console listing (BR4.1) |
| `backend/tests/test_context_manager.py` (existing, unchanged) | 2 | Still green; its assertions held with the new rendering |
| `backend/tests/test_reset.py` (existing, one test narrowed) | 8 | `test_unreadable_chunk_count_still_succeeds` now breaks only the chunk count (Step 12) |

- Unit-scoped command: **56 passed**, 0 failed (54 new).
- Full backend suite after the change: 326 tests, all passing (see "Final check").
- Measurement (NFR6.4): rebuild of 250 stored turns took 4.2 ms (printed by `test_rebuild_of_250_turns_stays_within_the_cap`, not asserted).
- Memory bound (NFR6.5, calculation): 50 messages x about 4,000 characters + a 2,000-character summary is about 0.2 MB per session; with the 200-session cap about 40 MB of agent history in the worst case.

## `except` sites (BR4.1)

| Site | After |
|---|---|
| `session_store.persist_turn_best_effort` | `component=session_store event=persist_failed session=<8> error=<Type>: <message>`; reply delivered (tested) |
| `session_store` missing `chat_turns` table | `component=session_store event=turns_table_missing`, once per store (tested) |
| `policy_agent._emit` | `component=policy_agent event=observer_failed error=...` (tested) |
| `orchestrator._emit` | `component=orchestrator event=observer_failed error=...` (tested) |
| `app/api/tools.py` listing | `component=tool_console event=list_tools_failed server=<name> error=...`; still shown down (tested) |
| `app/api/chat.py` `work()` | unchanged `error` event plus `component=chat event=turn_failed session=<8> error=...` (tested) |
| `app/api/chat.py` `LLMError` x2, `TimeoutError`; `policy_agent` `ValueError`, `LLMError` | unchanged: handled and visible |
| New: `session_store._rebuild` loader failure | `component=session_store event=rebuild_failed session=<8> error=...`, then 503 (tested) |
| New: `chat_turns.load_turns` `UndefinedTable` | returns no turns (unknown session), by design |

Left as they are (outside this unit's files, already surface their error): `agent/mcp_tools.py` (records the error per server), `app/services/mcp_manager.py` (`server_errors` or results), `app/api/health.py` (returns "down", by design in u1), `app/api/scenarios.py` (returns false).

## Final check

Run again after Step 12:
- Unit-scoped command (`unit-test-instructions.md`): **56 passed**, 0 failed.
- `COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full`: **all steps passed** (exit 0): lock files, structure (architecture, file size, CLAUDE.md, docs paths), ruff, ruff format, ESLint, Prettier, typecheck, Vitest, database, backend tests with coverage, frontend build, Vitest coverage, diff coverage.
- Backend suite: 326 tests collected (272 at baseline + 54 new), all passing inside the full check.
- **Changed-line coverage: 92%** (651 changed lines, 49 missing; floor 80%). Base `HEAD`, so the figure also counts the earlier units' uncommitted changes. Before Step 12 it was 92% of 641 lines.
  - This unit's tracked files: `agent/context_manager.py` 100%, `agent/orchestrator.py` 100%, `agent/policy_agent.py` 96.8% (line 231, the empty-reply fallback), `app/api/admin.py` 100%, `app/api/chat.py` 92.3% (line 171, the SSE keep-alive), `app/api/tools.py`, `app/config.py`, `app/schemas.py`, `app/services/session_store.py` 100%.
  - diff-cover does not measure untracked new files, so their line coverage from the same run: `agent/summary_facts.py` 95%, `app/services/chat_turns.py` 100% (after `test_load_turns_without_the_table_finds_no_turns_but_other_errors_raise` was added for its `UndefinedTable` branch; that test was written after the code, a coverage test rather than a Red step).

## Deviations from the plan

- Fact extraction went straight into `agent/summary_facts.py` (the Step 4 Refactor condition was certain to hold). `context_manager.py` is 181 lines, `summary_facts.py` 191 and `chat.py` 183: about the 180-line target, well under the 350-line check.
- `tests/test_context_bounds.py` passed the 350-line file-size check only after its builders and fakes moved to a new helper module `tests/context_helpers.py`; the unit-scoped command is unchanged.
- `tests/conftest.py` gained one import line so the shared `session_ids` fixture is visible to the session tests.
- `tests/test_context_manager.py` needed no change (the plan allowed updating its asserted summary text; it was not necessary).
- The empty-message 400 now comes before session resolution (an empty message never reads `chat_turns`).
- `persist_turn_best_effort` is now an instance method (to log the missing table once per store).
- The restart test runs triage `off` and checker `code` so the script holds only the policy agent's answers. The Checker approved the follow-up reply (it calls `get_refund_status`), so the brief's stop condition did not occur.
- The Step 5 test block was first appended with a shell heredoc; the file was later rewritten whole with the file tool.

## Deferred / not done here

- Frontend handling of `SESSION_NOT_FOUND`: u6.
- No test was written and left unexecuted in this stage.

## Step 12: Reset clears stored chat history (person's decision 2026-12-07)

The person's words: "when it hits reset in the ui then everything to be reset even chat history so delete that history".

- Contract first: `docs/api-contract.md` now says that under `POST /api/reset` Reset deletes every `chat_turns` row in a `chat_history` step and old session ids then get 404 `SESSION_NOT_FOUND`, and that the failing-step text can name `chat_history`. Under `POST /api/chat/stream` it notes that an empty message gets 400 before the session lookup. Response fields, `chats_ended` included, are unchanged, so `schemas.py` needed no change (there is no Reset response model).
- Red (`tests/test_chat_sessions.py`): `assert 2 == 0` (rows were left in `chat_turns`); `app.api.admin has no attribute 'clear_chat_history'` (2 tests).
- Green (`backend/app/api/admin.py`): `clear_chat_history(db_connect_fn)` skips a missing table (`to_regclass`) and otherwise runs `DELETE FROM chat_turns`. Reset runs it as the named step `chat_history` after seed and migrations, in a worker thread. A failure answers 500 `Reset failed at step chat_history: <error>` and logs `component=reset event=step_failed step=chat_history`, like the other steps; success logs `step_ok step=chat_history`. `run_step` now shares a `named_step` wrapper with it. The knowledge base is still untouched (tested).
- u3 test adjusted: `test_reset.py::test_unreadable_chunk_count_still_succeeds` broke the whole database connection, so Reset now fails at `chat_history` first. It breaks only the chunk count now, with the same assertions.
- Review fix: `SummaryFacts.render` shortens a single fact longer than the cap with "..." instead of hard-cutting the whole text, so the "N earlier facts omitted" line stays. Red: `test_one_fact_longer_than_the_cap_keeps_the_omitted_line` failed on `endswith(...)`.
- `docs/ai-dlc/architecture.md` "Session persistence" now describes rebuild from `chat_turns`, the 24-hour expiry, the 404 and Reset clearing the history. The #14 row in `docs/ai-dlc/work-plan.md` names the Reset change and its test.
