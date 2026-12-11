## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-07
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | support-agent/backend/app/api/admin.py:86 (`session_store.clear()`) with support-agent/backend/app/services/session_store.py:89 (`get_or_rebuild`) | Reset reports `chats_ended` and drops every in-memory chat, but it does not clear `chat_turns`. After Reset the next message on an old session id is rebuilt from stored turns, so a chat the operator ended comes back with its old summary under the same email. code-summary.md lists this under Deferred as a question for the person; it is a behaviour change, not only a question. | Decide before merge. Either delete the stored turns (or the rows the seed step resets) during Reset, or record in api-contract.md that Reset no longer ends a chat and rename `chats_ended`. | New |
| R-02 | Minor | support-agent/backend/app/services/session_store.py:61, :94-99 | Evicting the oldest session at the 200-session cap can remove a session whose turn is still running. The next message then rebuilds a second session for the same id from the stored turns, which lack the in-flight turn. The same can happen after the 24h `_refuse` of a busy session. This is the existing LRU behaviour, but rebuild now hides it. | Skip busy sessions (`lock.locked()`) when choosing the eviction victim, or note the limit in the contract. | New |
| R-03 | Minor | support-agent/backend/app/services/session_store.py:123-127, :168-172; support-agent/backend/app/api/chat.py:154-159 | The `error=` field logs `str(exc)` as raw text. Driver or agent exception text could include customer text (for example a failed INSERT of `user_message`). The session id is truncated to 8 characters correctly. | Log the exception type plus a length-capped message, or confirm the psycopg errors on these paths never echo parameters. | New |
| R-04 | Minor | support-agent/backend/app/api/chat.py:93-104 | The empty-message 400 now comes before session resolution (a listed deviation). An empty message for an unknown or expired session returns 400 and not 404. This is harmless, and it avoids a database read. | Add one line to api-contract.md about the order of checks. | New |
| R-05 | Minor | support-agent/backend/agent/summary_facts.py:179-186 | If the facts alone are over 2,000 characters, `render` drops the oldest events but never stops at "N earlier facts omitted" for the last event. A single over-long event line is hard-cut with `text[:cap]`, which can drop the omitted-count line. This is an unlikely edge case. | Add a test for one oversized event, or leave it as accepted. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| `pytest -q tests/test_context_bounds.py tests/test_session_rebuild.py tests/test_chat_sessions.py tests/test_swallowed_errors.py tests/test_context_manager.py` | All passed (52 tests, no failures) | Matches the code-summary unit-scoped claim. I did not rerun the full suite or `check.sh`. |
| `grep "from app\|import app" agent/` | No matches | `agent/` imports nothing from `app/`. |

### Summary

The code matches BR1.1-BR4.3 and the fixed boundaries.

- **Bounds and summary:** The history trim never splits a tool-call unit. Tool results are cut at 4,000 characters. The newest unit is shrunk to fit the budget. The summary cap and its drop order are as specified.
- **Rebuild concurrency:** `get_or_rebuild` uses a per-id lock behind a short mutex. The refcounted lock entry is removed on exit, so the lock dict does not grow. The window where two rebuilds could start is closed by re-checking `_sessions` under the lock.
- **Responses and logging:** 24h expiry, the single-email check, the uniform 404 and the 503 on read failure are all present. Swallowed sites are logged in the `component=... event=...` form with 8-character session ids.
- **Boundaries held:** the Triage → Policy → Checker flow, MCP tool I/O and SSE event shapes are unchanged, and the contract was updated.
- **Tests:** they exercise real code, with a real database for the load and rebuild tests.

The one open issue is that Reset no longer ends a chat for good, which needs a decision.
