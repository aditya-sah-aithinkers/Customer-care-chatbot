# Entities: u6-chat-ui

Sources:
- `inception/units-generation/unit-of-work.md` (U6)
- `inception/requirements-analysis/requirements.md` (FR1.4, FR5.4, FR7.1-FR7.5, NFR3)
- answers Q1-Q4 in `functional-design-questions.md`
- `docs/api-contract.md`: the u4 `SESSION_NOT_FOUND` response and u5's `GET /api/operator/status`
- the existing frontend in `support-agent/frontend/src/`

There is no `components.md`; the existing page, components and hooks stand in for the domain design. Everything here is frontend state; nothing new is stored on the server.

```yaml
entities:
  - name: OperatorAccess
    description: Whether operator tools may be shown in this browser tab.
    attributes:
      - { name: enabled, type: boolean, required: true, constraints: "from GET /api/operator/status" }
      - { name: token, type: secret string, required: false, constraints: "kept in sessionStorage only; sent as Authorization: Bearer; never rendered or logged" }
      - { name: authorized, type: boolean, required: true, defaults: false, constraints: "true only when the status route says authorized: true for the stored token" }
  - name: ScreenMode
    description: Which view is shown.
    attributes:
      - { name: value, type: enum, required: true, allowed: [customer, operator], defaults: customer,
          constraints: "operator only when OperatorAccess.enabled and authorized" }
  - name: ChatSession
    description: The browser's current conversation.
    attributes:
      - { name: session_id, type: string, required: false }
      - { name: customer_email, type: string, required: true }
      - { name: draft, type: string, required: true, defaults: "", constraints: "the composer text; kept when a session ends (Q4)" }
      - { name: notice, type: string, required: false, constraints: "shown once after an automatic new session" }
  - name: Passage
    description: One retrieved knowledge passage shown in the Knowledge tab.
    attributes:
      - { name: text, type: string, required: true }
      - { name: similarity, type: number, required: false, constraints: "shown to 2 decimals; missing or not a number shows n/a" }
  - name: DesignRecord
    description: The dated critique and research note in docs/design/.
    attributes:
      - { name: critique, type: file, required: true, constraints: "docs/design/<date>-chat-ui-critique.md, written before any UI file changes (FR7.1)" }
      - { name: research, type: file, required: true, constraints: "docs/design/<date>-support-chat-research.md, 5 references and the decisions (FR7.2)" }
```

## Summary

| Entity | Where | Change |
|---|---|---|
| OperatorAccess | Hook state + sessionStorage | New |
| ScreenMode | Page state | New: customer by default |
| ChatSession | `useChatStream` | Adds the draft kept on session end, and the notice |
| Passage | Knowledge tab | Types match the backend (`text`, `similarity`) |
| DesignRecord | `docs/design/` | New critique and research note |
