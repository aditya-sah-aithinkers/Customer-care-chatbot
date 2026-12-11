# Performance Requirements: u4-context-and-resilience

Sources: `inception/requirements-analysis/requirements.md` (FR5.5, FR6.1-FR6.3, NFR1, NFR5, NFR6, NFR9), `construction/u4-context-and-resilience/functional-design/rules.md` (BR1.1-BR4.3) and `functional-spec.md` (W1-W5), `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, answers Q1-Q7 in `functional-design/functional-design-questions.md`.

No question was needed: NFR6 sets the bounds (28,000-character payload, 50 messages) and Q1-Q7 settled the rest.

| ID | Requirement | Verification |
|---|---|---|
| NFR6.11 | `MAX_CONTEXT_CHARS` below 8,000 is refused at start-up with a clear config error, so the system prompt plus a full summary always leaves room for a turn | Test on config loading |
| NFR6.1 | Every LLM payload is at most `MAX_CONTEXT_CHARS` characters (default 28,000), counting system prompt, summary, message text and tool-call JSON (BR1.3) | Test: 60 scripted turns with large tool results; every payload the scripted LLM receives is within budget |
| NFR6.2 | The Policy agent's history holds at most 50 messages besides the system prompt after every turn (BR1.1) | Test: history length after each of 60 turns |
| NFR6.3 | A single tool result is at most 4,000 characters plus the marker in history and payload (BR1.2) | Test: a 20,000-character result |
| NFR6.4 | Rebuilding a session reads its turns with one indexed query (`chat_turns_session_idx`) and folds them all (BR3.4); the summary stays within its 2,000-character cap (BR2.2) however many turns there are | Test: rebuild of 250 stored turns gives a summary of at most 2,000 characters that keeps the refund and ticket facts; rebuild time is recorded in the test output as a measurement, not asserted |
