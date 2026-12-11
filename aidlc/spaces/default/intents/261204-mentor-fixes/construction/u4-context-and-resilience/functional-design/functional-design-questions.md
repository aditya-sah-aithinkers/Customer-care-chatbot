# Functional Design Questions: u4-context-and-resilience

Sources: `inception/units-generation/unit-of-work.md` (U4), `unit-of-work-story-map.md` (FR5.5, FR6.1-FR6.3, NFR6, NFR9), `inception/requirements-analysis/requirements.md`, and the current code: `backend/agent/context_manager.py`, `backend/agent/policy_agent.py`, `backend/app/services/session_store.py`, `backend/app/api/chat.py`, `backend/db/migrations/005_chat_turns.sql`, `docs/api-contract.md`. There is no `components.md`; the existing code is the domain design.

What the code does today:
- `PolicyAgent.messages` grows without limit. `ContextManager.fit_messages` only trims what is sent to the model (28,000-character budget, last 8 units), and its summary keeps order IDs, tool names and a few snippets, but no amounts, refund or store-credit outcomes, or ticket numbers.
- Sessions live only in memory. `chat_turns` stores `session_id`, `customer_email`, `user_message`, `assistant_reply` and `created_at` for every turn, but nothing reads it back. After a restart, `POST /api/chat/stream` answers HTTP 404 with the text "Chat session expired. Start a new conversation."
- `persist_turn_best_effort`, `PolicyAgent._emit` (observer events), the tool console (`app/api/tools.py`) and the orchestrator each catch exceptions and drop them silently.

## Q1. After a restart, how is a session's context rebuilt from `chat_turns`?
A. Load the stored turns in order: older turns are folded into the rolling summary, and the most recent turns come back as user/assistant messages, all within the same bounds as a live session (Recommended)
B. Fold every stored turn into the summary only; no messages are replayed
X. Other (please specify)

[Answer]: B

## Q2. When is a session id "unknown or expired"?
A. Unknown: not in memory and no stored turns. Expired: its last stored turn is older than 24 hours. Both get "session not found" (Recommended)
B. Unknown only: any session with stored turns is rebuilt, however old
C. Unknown, or older than a different limit (please specify)
X. Other (please specify)

[Answer]: A

## Q3. Rebuilding a session also needs to know whose it is. What is checked?
A. The customer email comes from the stored turns; the rebuilt session belongs to that customer, and a session id with turns from more than one email is treated as not found (Recommended)
B. No check: rebuild with the email of the first stored turn
X. Other (please specify)

[Answer]: A

## Q4. The "session not found" response (a REST contract change, written to `docs/api-contract.md` and `schemas.py` first)?
A. HTTP 404 with `{ "detail": { "code": "SESSION_NOT_FOUND", "message": "This conversation has ended. Start a new one." } }`, so the frontend (u6) can recognise it by `code` (Recommended)
B. Keep HTTP 404 with a plain text `detail`, only changing the wording
C. HTTP 410 Gone with the coded body
X. Other (please specify)

[Answer]: A

## Q5. How large may one tool result be in the payload before it is truncated?
A. 4,000 characters; longer results are cut and end with `[truncated: N more characters]`, and the whole payload still stays within the 28,000-character budget (Recommended)
B. 8,000 characters, same marker
X. Other (please specify)

[Answer]: A

## Q6. Where does the rolling summary take its facts (order IDs, amounts, refund and store-credit outcomes, ticket numbers) from?
A. From the structured tool results first (refund, store-credit and ticket tools return these fields), plus order IDs and amounts found in the conversation text; facts are kept across summaries and never dropped while under a size cap (Recommended)
B. From the conversation text only, with patterns
X. Other (please specify)

[Answer]: A

## Q7. Saving a turn to `chat_turns` fails (database down)?
A. Log it with component, event and error, and still deliver the reply; that turn will be missing from a later rebuild (Recommended)
B. Send an `error` event to the browser after the reply
X. Other (please specify)

[Answer]: A
