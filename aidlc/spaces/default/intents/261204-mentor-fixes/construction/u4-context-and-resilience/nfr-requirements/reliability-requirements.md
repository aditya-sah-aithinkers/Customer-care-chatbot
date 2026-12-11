# Reliability Requirements: u4-context-and-resilience

Sources: `inception/requirements-analysis/requirements.md` (FR5.5, FR6.1-FR6.3, NFR1, NFR5, NFR6, NFR9), `construction/u4-context-and-resilience/functional-design/rules.md` (BR1.1-BR4.3) and `functional-spec.md` (W1-W5), `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, answers Q1-Q7 in `functional-design/functional-design-questions.md`.

No question was needed: NFR6 sets the bounds (28,000-character payload, 50 messages) and Q1-Q7 settled the rest.

| ID | Requirement | Verification |
|---|---|---|
| NFR9.1 | A backend restart no longer ends a conversation: a follow-up within 24 hours is answered with the earlier turns in the summary (BR3.1, BR3.4) | Test: stored turns, fresh session store, follow-up; scripted LLM sees the summary |
| NFR9.2 | A failure to save a turn never loses the reply (BR4.2) | Test with a failing database connection |
| NFR9.3 | A failure in an observer (UI stream) never stops the agent's reply (BR4.3) | Test with an observer that raises |
| NFR9.4 | Eviction never splits a tool call from its results, so the provider never rejects a payload for orphaned tool results (BR1.1) | Test: every payload in a 60-turn run has each tool result directly after its call |
| NFR9.5 | If reading `chat_turns` fails during rebuild (database down), the message gets HTTP 503 with `{ "detail": "Chat history is unavailable right now. Try again shortly." }` (same plain-string `detail` form as the existing 503 for a reset), not `SESSION_NOT_FOUND`, and the failure is logged (BR3.7) | Test with a failing database connection |
