# Security Requirements: u4-context-and-resilience

Sources: `inception/requirements-analysis/requirements.md` (FR5.5, FR6.1-FR6.3, NFR1, NFR5, NFR6, NFR9), `construction/u4-context-and-resilience/functional-design/rules.md` (BR1.1-BR4.3) and `functional-spec.md` (W1-W5), `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, answers Q1-Q7 in `functional-design/functional-design-questions.md`.

No question was needed: NFR6 sets the bounds (28,000-character payload, 50 messages) and Q1-Q7 settled the rest.

| ID | Requirement | Verification |
|---|---|---|
| NFR5.1 | The session id is the credential for continuing a chat: it stays a random 128-bit value from `chat/start` (`uuid4().hex`), and logs show at most its first 8 characters | Test: every log line captured during a turn, a rebuild and a refused session contains no full session id. No rate limit on guessing ids: accepted risk for the local demo, since a 128-bit random id cannot practically be guessed |
| NFR5.2 | A rebuilt session belongs only to the single email stored with its turns; mixed emails give 404 `SESSION_NOT_FOUND` (BR3.3) | Test with turns from two emails |
| NFR5.3 | The 404 body reveals nothing about why (unknown, expired or mixed all give the same code and message) (BR3.5) | Test: the three cases return identical bodies |
| NFR5.4 | Rebuild reads `chat_turns` with bound parameters only; no turn text is executed or interpreted beyond pattern matching for facts | Review; existing query style |
| NFR5.5 | Logged errors carry `<ExceptionType>: <message>` only; no stack trace or customer message text goes to the browser, and log lines do not include customer message text | Tests on the log lines of BR4.1 |
| NFR1.1 | New and changed code reaches 80% changed-line coverage (`check.sh --full`) | diff-coverage step |
