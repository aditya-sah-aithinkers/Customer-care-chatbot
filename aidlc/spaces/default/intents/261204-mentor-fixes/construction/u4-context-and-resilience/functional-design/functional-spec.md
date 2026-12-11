# Functional Specification: u4-context-and-resilience

Sources: `inception/units-generation/unit-of-work.md` (U4), `unit-of-work-story-map.md` (FR5.5, FR6.1-FR6.3, NFR6, NFR9), `inception/requirements-analysis/requirements.md`, answers Q1-Q7 in `functional-design-questions.md`; data shape in `entities.md`, decision logic in `rules.md`. There is no `stories.md` and no `components.md`; the existing code (`agent/context_manager.py`, `agent/policy_agent.py`, `app/services/session_store.py`, `app/api/chat.py`) is the de-facto domain design.

Fixed boundaries: the Triage -> Policy -> Checker sequence, every MCP tool's inputs and outputs, and the SSE event shapes do not change. The only API change is the coded 404 body (BR3.5), written to `docs/api-contract.md` and `schemas.py` first. The frontend's handling of it belongs to u6.

## W1. Adding to the Policy agent's history

1. A message is added (customer text, assistant reply, tool-call message, tool result).
2. A tool result longer than 4,000 characters is cut with `[truncated: N more characters]` (BR1.2).
3. If the history now holds more than 50 messages besides the system prompt, evict the oldest whole units (tool call + its results together) and fold them into the summary (BR1.1, BR2.1).

## W2. Building a model payload

1. Start from the system prompt, the summary (if any) and the history units.
2. While over the budget (default 28,000 characters, `MAX_CONTEXT_CHARS`), evict the oldest unit into the summary (BR1.3).
3. The newest unit always stays; if it alone is over budget, cut its tool results further with the same marker (BR1.3).

## W3. Folding into the rolling summary

1. For each folded unit or stored turn, in order:
   - refund / store-credit / ticket tool results -> a fact with order, amount, outcome and id (BR2.1);
   - order IDs (`E` + 4 or more digits) and money amounts in the text -> facts;
   - first line of customer text and assistant text -> a short note.
2. Merge with the existing facts (no duplicates; order kept).
3. Render: facts first (orders, refunds, store credit, tickets, amounts), then notes; cap at 2,000 characters, dropping notes first, then the oldest facts with "N earlier facts omitted" (BR2.2).

Example (FR6.2): folding "refund of 25.00 on order E10042 succeeded" and "ticket 7 opened" renders a summary that contains `E10042`, `25.00`, `refund ... succeeded` and the ticket id `7`.

## W4. A chat message arrives (`POST /api/chat/stream`)

1. Session in memory:
   - last used more than 24 hours ago -> drop it, answer 404 `SESSION_NOT_FOUND` (BR3.2);
   - otherwise continue as today.
2. Session not in memory -> read its stored turns ordered by `turn_id` (BR3.1):
   - reading fails -> 503, logged, nothing kept (BR3.7);
   - none -> 404 `SESSION_NOT_FOUND`;
   - last `created_at` more than 24 hours ago -> 404 (BR3.2);
   - more than one `customer_email` -> 404 (BR3.3);
   - otherwise create the session for that email (`origin: rebuilt`, last use = now) and fold every stored turn into the new agent's summary; the history holds only the system prompt (BR3.4).
   - Rebuild happens under a store-wide guard: a second message for the same id that arrives during the rebuild waits and then uses the same session and its lock (BR3.6).
3. The 404 is returned before streaming starts: `{ "detail": { "code": "SESSION_NOT_FOUND", "message": "This conversation has ended. Start a new one." } }` (BR3.5).
4. Handle the turn as today (Triage -> Policy -> Checker unchanged), then save the turn; a save failure is logged and the reply still goes out (BR4.2).

## W5. Failures that were swallowed

| Place today | Now (BR4.1) | Conversation |
|---|---|---|
| `SessionStore.persist_turn_best_effort` | `component=session_store event=persist_failed error=...` | Reply delivered (BR4.2) |
| `chat_turns` table missing (silent skip today) | `component=session_store event=turns_table_missing` (once per process) | Reply delivered; nothing stored |
| `PolicyAgent._emit` (observer) | `component=policy_agent event=observer_failed error=...` | Turn continues (BR4.3) |
| `SupportOrchestrator._emit` (observer) | `component=orchestrator event=observer_failed error=...` | Turn continues (BR4.3) |
| `app/api/tools.py` tool listing | `component=tool_console event=list_tools_failed server=<name> error=...` | Server shown as down, as today |

Errors are logged as `<ExceptionType>: <message>`; no stack trace is sent to the browser.

## State: a chat session

```mermaid
stateDiagram-v2
    [*] --> Active: chat/start
    Active --> Active: message (within 24 h)
    Active --> Gone: backend restart
    Gone --> Active: message, stored turns, one email, last turn within 24 h (rebuilt)
    Gone --> NotFound: message, no turns / older than 24 h / several emails
    Active --> NotFound: message after 24 h idle
    NotFound --> [*]: 404 SESSION_NOT_FOUND
```

Text version: a session is active from start. A restart removes it from memory; the next message rebuilds it from its stored turns if they exist, belong to one email and are less than 24 hours old. Otherwise, or after 24 idle hours, the message gets 404 `SESSION_NOT_FOUND`.

## Entity relationships (derived from `entities.md`)

```mermaid
erDiagram
    ChatSession ||--o{ ChatTurn : "session_id"
    ChatSession ||--o| AgentHistory : "first message"
    AgentHistory ||--|| RollingSummary : "folds into"
```

## Rules summary (derived from `rules.md`)

| Workflow | Rules |
|---|---|
| W1 History | BR1.1, BR1.2 |
| W2 Payload | BR1.3 |
| W3 Summary | BR2.1, BR2.2 |
| W4 Message / rebuild | BR3.1-BR3.7, BR4.2 |
| W5 Failures | BR4.1, BR4.3 |

## Acceptance scenarios (tests in Code Generation)

| Scenario | Expected | Covers |
|---|---|---|
| A session with 60 turns (scripted LLM, tool calls included), then one more message | History at most 50 messages; no tool result without its call | FR6.1, BR1.1 |
| One tool result of 20,000 characters | Cut at 4,000 with the marker; payload within 28,000 | FR6.1, BR1.2, BR1.3 |
| Refund 25.00 on E10042 succeeded, ticket opened, then folded | Summary contains E10042, 25.00, the refund outcome and the ticket id | FR6.2, BR2.1 |
| Many facts and notes | Summary at most 2,000 characters; notes dropped first | BR2.2 |
| Stored turns, new process (fresh session store), follow-up message | Session rebuilt; summary holds the earlier turns; reply consistent (scripted LLM sees them) | FR6.3, BR3.1, BR3.4 |
| Unknown id; id with last turn 25 hours ago; id with turns from two emails | 404 `SESSION_NOT_FOUND` each | FR6.3, BR3.2, BR3.3, BR3.5 |
| Two first messages for the same restarted id at once | One rebuild; both turns handled in order on the same session | FR6.3, BR3.6 |
| Observer raises during a turn | Log line names component and error; reply still completes | FR5.5, BR4.3 |
| Turn save fails | Log line; reply delivered | FR5.5, BR4.2 |
| Tool listing fails for one server | Log line; server shown down | FR5.5, BR4.1 |
