# Entities: u4-context-and-resilience

Sources: `inception/units-generation/unit-of-work.md` (U4), `inception/requirements-analysis/requirements.md` (FR5.5, FR6.1-FR6.3, NFR6, NFR9), answers Q1-Q7 in `functional-design-questions.md`, and the existing code (`agent/context_manager.py`, `agent/policy_agent.py`, `app/services/session_store.py`, `app/api/chat.py`, `db/migrations/005_chat_turns.sql`, `docs/api-contract.md`). There is no `components.md`; the existing code structure stands in for the domain design. No new table or column: `ChatTurn` is the existing `chat_turns` table.

```yaml
entities:
  - name: ChatSession
    description: One customer conversation held in memory by the session store.
    attributes:
      - { name: session_id, type: string, required: true, unique: true }
      - { name: customer_email, type: string, required: true }
      - { name: last_used, type: timestamp, required: true }
      - { name: origin, type: enum, required: true, allowed: [started, rebuilt],
          constraints: "rebuilt = restored from ChatTurn after a restart" }
    relationships:
      - { to: AgentHistory, cardinality: "1 to 0..1", direction: "created on the first message" }
      - { to: ChatTurn, cardinality: "1 to 0..n", direction: "ChatTurn.session_id = session_id" }

  - name: ChatTurn
    description: One stored customer message and assistant reply (existing chat_turns table).
    attributes:
      - { name: turn_id, type: integer, required: true, unique: true, constraints: "increasing; gives the order" }
      - { name: session_id, type: string, required: true }
      - { name: customer_email, type: string, required: true }
      - { name: user_message, type: text, required: true }
      - { name: assistant_reply, type: text, required: true }
      - { name: created_at, type: timestamp, required: true }

  - name: AgentHistory
    description: The Policy agent's in-memory message list for one session (system prompt plus conversation units).
    attributes:
      - { name: messages, type: list of message, required: true, max: 50,
          constraints: "at most 50 messages besides the system prompt; a tool-call message and its tool results form one unit and are never split" }
    relationships:
      - { to: RollingSummary, cardinality: "1 to 1", direction: "evicted units are folded into it" }

  - name: RollingSummary
    description: A compact note of the facts from evicted or rebuilt turns, sent to the model as a system message.
    attributes:
      - { name: order_ids, type: list of string, required: true, constraints: "pattern E followed by 4+ digits" }
      - { name: amounts, type: list of string, required: true, constraints: "money amounts with what they belong to" }
      - { name: refunds, type: list of fact, required: true, constraints: "order, amount, outcome, refund id" }
      - { name: store_credits, type: list of fact, required: true, constraints: "order, amount, outcome, credit id" }
      - { name: tickets, type: list of string, required: true, constraints: "escalation ticket ids" }
      - { name: notes, type: list of string, required: true, constraints: "short customer/assistant snippets; dropped first when over the cap" }
      - { name: text, type: text, required: true, max: 2000, constraints: "rendered size cap in characters" }

  - name: ModelPayload
    description: The message list sent to the LLM for one call.
    attributes:
      - { name: size, type: integer, required: true, max: 28000, constraints: "characters, including summary and tool-call JSON (NFR6, MAX_CONTEXT_CHARS)" }
      - { name: tool_result_size, type: integer, required: true, max: 4000, constraints: "characters per tool result; longer results end with the truncation marker" }

  - name: SessionNotFoundError
    description: The API error for an unknown, expired or ambiguous session id.
    attributes:
      - { name: status, type: integer, required: true, allowed: [404] }
      - { name: code, type: string, required: true, allowed: [SESSION_NOT_FOUND] }
      - { name: message, type: string, required: true, defaults: "This conversation has ended. Start a new one." }
```

## Summary

| Entity | Stored? | Change in this unit |
|---|---|---|
| ChatSession | Memory | Can be rebuilt from ChatTurn; expires after 24 hours |
| ChatTurn | Yes (`chat_turns`) | Unchanged shape; now read back for rebuild |
| AgentHistory | Memory | New bound: 50 messages, units kept whole |
| RollingSummary | Memory | Keeps amounts, refund / store-credit outcomes, tickets; 2,000-character cap |
| ModelPayload | Sent per call | 28,000 budget kept; tool results cut at 4,000 with a marker |
| SessionNotFoundError | HTTP response | New coded 404 body (contract first) |
