# Business Rules: u4-context-and-resilience

Sources: `inception/requirements-analysis/requirements.md` (FR5.5, FR6.1-FR6.3, NFR6, NFR9), `inception/units-generation/unit-of-work.md` (U4), answers Q1-Q7 in `functional-design-questions.md`, entities in `entities.md`.

```yaml
rules:
  - id: BR1.1
    statement: The Policy agent holds at most 50 messages besides its system prompt; when a new message would exceed that, the oldest whole units are evicted and folded into the rolling summary.
    category: constraint
    applies_to: [AgentHistory, RollingSummary]
    trigger: a message is added to the agent history
    logic: IF the history would hold more than 50 messages THEN remove the oldest units (a tool-call message with all its tool results counts as one unit) until it holds 50 or fewer AND fold them into the summary (BR2.1); the newest unit is never evicted, so a single unit of more than 50 messages is kept whole and BR1.3 bounds its size
    violation: memory grows without limit, or a tool result is separated from its call and the model call fails
    source: [FR6.1, NFR6]
  - id: BR1.2
    statement: A tool result longer than 4,000 characters is cut, and the cut ends with a visible marker.
    category: calculation
    applies_to: [ModelPayload, AgentHistory]
    trigger: a tool result is added to the history
    logic: IF a tool result's text is longer than 4,000 characters THEN keep the first 4,000 and append "[truncated: N more characters]"
    violation: one large result fills the model budget
    source: [FR6.1, NFR6, Q5]
  - id: BR1.3
    statement: Every model payload, including the summary and tool-call data, stays within the configured budget (default 28,000 characters).
    category: constraint
    applies_to: [ModelPayload]
    trigger: a payload is built for an LLM call
    logic: IF the payload is over budget THEN evict the oldest units from the history into the summary (they leave the history too, so later payloads do not repeat the work) until it fits; the newest unit always stays, and IF it alone is over budget THEN its tool results are cut further (same marker, down to 200 characters each) and its oldest tool results are replaced by "[result omitted to fit the context budget]" until it fits
    violation: the model call fails or is silently cut by the provider
    source: [FR6.1, NFR6]
  - id: BR2.1
    statement: The rolling summary keeps the facts the checker relies on - order IDs, amounts, refund and store-credit outcomes, escalation ticket numbers - taken from structured tool results first and from conversation text.
    category: policy
    applies_to: [RollingSummary]
    trigger: units are evicted, or a session is rebuilt
    logic: IF a refund, store-credit or ticket tool result is folded THEN record its order, amount, outcome and id; record order IDs (E + 4 or more digits), money amounts (a number with two decimals, with or without a currency sign) and ticket references ("ticket" or "escalation" followed by a number, or T-<number>) found in folded text; carry every earlier fact forward. Rebuilt sessions have text only (chat_turns holds no tool results)
    violation: after compaction the agent forgets a refund it made and the checker cannot verify the reply
    source: [FR6.2, Q6]
  - id: BR2.2
    statement: The rendered summary is at most 2,000 characters; snippets are dropped before facts, and if facts alone exceed the cap the oldest facts are dropped with a count of what was dropped.
    category: constraint
    applies_to: [RollingSummary]
    trigger: the summary is rendered
    logic: IF the summary text is over 2,000 characters THEN drop notes (oldest first), then plain amounts and order IDs not tied to a refund, store credit or ticket (oldest first), and only then the oldest refund, store-credit and ticket facts, AND add "N earlier facts omitted"
    violation: the summary itself breaks the payload budget
    source: [FR6.2, NFR6]
  - id: BR3.1
    statement: A message for a session that is not in memory rebuilds it from its stored turns; a session with no stored turns is not found.
    category: policy
    applies_to: [ChatSession, ChatTurn]
    trigger: POST /api/chat/stream with a session id not in memory
    logic: IF stored turns exist for the id AND BR3.2 and BR3.3 pass THEN create the session with origin rebuilt ELSE answer SessionNotFoundError (BR3.5)
    violation: every backend restart ends every conversation
    source: [FR6.3]
  - id: BR3.2
    statement: A session whose last turn is older than 24 hours is expired, whether it is in memory or stored.
    category: validation
    applies_to: [ChatSession, ChatTurn]
    trigger: POST /api/chat/stream
    logic: IF the session's last use (in memory) or last stored turn (rebuild) is more than 24 hours ago THEN answer SessionNotFoundError AND drop it from memory; a rebuilt session's last use is set to the time of the rebuild
    violation: very old conversations come back with stale context
    source: [FR6.3, Q2]
  - id: BR3.3
    statement: A rebuilt session belongs to the customer email of its stored turns; turns with more than one email make the session not found.
    category: authorization
    applies_to: [ChatSession, ChatTurn]
    trigger: rebuild
    logic: IF the stored turns for the id carry exactly one email THEN the rebuilt session belongs to it ELSE answer SessionNotFoundError. Trust basis: the stream request carries no identity of its own, so possession of the session id is the credential (a random 128-bit id issued by chat/start, never logged in full); this check keeps a corrupted or mixed record from being rebuilt under a wrong email
    violation: one customer's conversation continues under another customer's identity
    source: [FR6.3, Q3]
  - id: BR3.4
    statement: Rebuilding folds every stored turn, in order, into the rolling summary; no message is replayed into the history.
    category: policy
    applies_to: [RollingSummary, AgentHistory]
    trigger: rebuild
    logic: IF a session is rebuilt THEN its summary = BR2.1 applied to all stored turns in turn order AND its history holds only the system prompt
    violation: the follow-up reply contradicts what was said before the restart
    source: [FR6.3, Q1]
  - id: BR3.6
    statement: A session is rebuilt at most once; concurrent first messages for the same id share the one rebuilt session.
    category: constraint
    applies_to: [ChatSession]
    trigger: two messages for the same not-in-memory id arrive together
    logic: IF a rebuild for an id is in progress THEN the other message waits for it AND uses the same session (and its per-session lock) instead of rebuilding again
    violation: two rebuilt sessions overwrite each other and a turn is lost
    source: [FR6.3]
  - id: BR3.7
    statement: If stored turns cannot be read during a rebuild, the message gets HTTP 503 and the failure is logged; it is not treated as not found.
    category: policy
    applies_to: [ChatSession, ChatTurn]
    trigger: reading chat_turns fails during BR3.1
    logic: IF the read fails THEN log component=session_store event=rebuild_failed with the error AND respond 503 "Chat history is unavailable right now. Try again shortly." AND keep nothing in memory, so a retry rebuilds
    violation: a database outage tells the customer their conversation has ended
    source: [FR6.3, FR5.5]
  - id: BR3.5
    statement: An unknown, expired or ambiguous session id gets HTTP 404 with code SESSION_NOT_FOUND and a plain message.
    category: validation
    applies_to: [SessionNotFoundError]
    trigger: BR3.1, BR3.2 or BR3.3 refuses the session
    logic: respond 404 with detail { code SESSION_NOT_FOUND, message "This conversation has ended. Start a new one." } before any streaming starts
    violation: the frontend cannot tell an ended session from another error and cannot start a new one
    source: [FR6.3, Q4]
  - id: BR4.1
    statement: Every exception that is swallowed today is logged with component, event and error, and the conversation continues as before.
    category: policy
    applies_to: [ChatSession]
    trigger: an exception in the session store (turn save, or the chat_turns table missing), an observer event (Policy agent or orchestrator), or the tool console listing; the Code Generation plan lists every `except` site in the changed files and states for each whether it is logged here or re-raised
    logic: IF such an exception happens THEN log one line "component=<name> event=<what> error=<type: message>" AND carry on exactly as today
    violation: failures disappear without a trace (mentor #22)
    source: [FR5.5, NFR9]
  - id: BR4.2
    statement: When saving a turn fails, the failure is logged and the reply is still delivered.
    category: policy
    applies_to: [ChatTurn]
    trigger: writing a ChatTurn fails
    logic: IF the insert fails THEN log component=session_store event=persist_failed with the error AND deliver the reply; the turn will be missing from a later rebuild
    violation: a database hiccup hides the reply, or is silently lost
    source: [FR5.5, Q7]
  - id: BR4.3
    statement: A failure inside an observer event never stops the chat reply.
    category: policy
    applies_to: [ChatSession]
    trigger: the event observer raises
    logic: IF the observer raises THEN log it (BR4.1) AND continue the turn to its reply
    violation: a broken UI stream aborts the agent
    source: [FR5.5]
```

## Summary

| ID | Rule | Source |
|---|---|---|
| BR1.1 | History at most 50 messages; whole units evicted into summary | FR6.1, NFR6 |
| BR1.2 | Tool result cut at 4,000 characters with marker | FR6.1, Q5 |
| BR1.3 | Payload within 28,000-character budget | FR6.1, NFR6 |
| BR2.1 | Summary keeps orders, amounts, refund / store-credit outcomes, tickets | FR6.2, Q6 |
| BR2.2 | Summary capped at 2,000 characters; notes dropped before facts | FR6.2, NFR6 |
| BR3.1 | Unknown-in-memory session rebuilt from stored turns | FR6.3 |
| BR3.2 | 24-hour expiry | FR6.3, Q2 |
| BR3.3 | Rebuilt session owned by its single stored email | FR6.3, Q3 |
| BR3.4 | Rebuild folds stored turns into the summary only | FR6.3, Q1 |
| BR3.5 | 404 `SESSION_NOT_FOUND` | FR6.3, Q4 |
| BR3.6 | Rebuild at most once; concurrent first messages share it | FR6.3 |
| BR3.7 | Database failure during rebuild gives 503, not not-found | FR6.3, FR5.5 |
| BR4.1 | Swallowed exceptions logged; behaviour unchanged | FR5.5, NFR9 |
| BR4.2 | Turn-save failure logged; reply still delivered | FR5.5, Q7 |
| BR4.3 | Observer failure never stops the reply | FR5.5 |
