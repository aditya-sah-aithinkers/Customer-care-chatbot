# Tech Stack Decisions: u4-context-and-resilience

Sources: `inception/requirements-analysis/requirements.md` (FR5.5, FR6.1-FR6.3, NFR1, NFR5, NFR6, NFR9), `construction/u4-context-and-resilience/functional-design/rules.md` (BR1.1-BR4.3) and `functional-spec.md` (W1-W5), `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, answers Q1-Q7 in `functional-design/functional-design-questions.md`.

No question was needed: NFR6 sets the bounds (28,000-character payload, 50 messages) and Q1-Q7 settled the rest.

No new dependency.

| ID | Area | Choice | Rationale |
|---|---|---|---|
| NFR6.7 | History bound | `ContextManager` gains a `trim_history(messages)` step used by `PolicyAgent` after each append; the existing unit grouping (`_group_units`) defines what moves together | One place for all bounds; the grouping already keeps tool pairs |
| NFR6.8 | Summary | Structured facts kept in a small dataclass inside `ContextManager` and rendered to text; facts from `issue_refund`, `issue_store_credit`, `create_escalation`, `get_refund_status`, `get_ticket_status` results; text patterns for order IDs, amounts and ticket references | FR6.2, Q6 |
| NFR6.9 | Rebuild | `SessionStore.get_or_rebuild(session_id, load_turns)` with one `asyncio.Lock` per session id being rebuilt (a dict of in-flight rebuild locks, itself guarded by a short store mutex), so one id rebuilds once while different ids rebuild in parallel (BR3.6, NFR6.6); `load_turns` reads `chat_turns` with one query; the chat route calls it and the orchestrator receives the rebuilt summary through a new optional argument | Keeps `main.py` wiring-only and the Triage -> Policy -> Checker sequence unchanged |
| NFR6.10 | Error body | FastAPI `HTTPException(404, detail={"code": "SESSION_NOT_FOUND", "message": ...})` with a `SessionNotFound` Pydantic model in `schemas.py` and a line in `docs/api-contract.md`, both written first | Contract first; Q4 |
| NFR9.9 | Logging | Standard `logging` with the existing `component=... event=...` key-value style used by `init_db` and health | Matches NFR9 lines from u1 |
| NFR1.2 | Tests | pytest with the scripted LLM (`tests/scripted.py`), a fake session store clock for expiry, `shop_test` for `chat_turns`, caplog for log lines | team.md Testing Posture |

## Rejected

- **Replaying recent turns as messages on rebuild** (Q1 A): the person chose summary-only.
- **Redis or a database session table**: `chat_turns` already holds what rebuild needs; no new infrastructure for a local demo.
- **Token counting with a tokenizer library**: the budget is in characters (NFR6); a new dependency for no gain.
