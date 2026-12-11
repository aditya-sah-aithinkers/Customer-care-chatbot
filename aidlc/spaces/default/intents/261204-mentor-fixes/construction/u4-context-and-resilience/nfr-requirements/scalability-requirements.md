# Scalability Requirements: u4-context-and-resilience

Sources: `inception/requirements-analysis/requirements.md` (FR5.5, FR6.1-FR6.3, NFR1, NFR5, NFR6, NFR9), `construction/u4-context-and-resilience/functional-design/rules.md` (BR1.1-BR4.3) and `functional-spec.md` (W1-W5), `aidlc/spaces/default/codekb/FDE_new/technology-stack.md`, answers Q1-Q7 in `functional-design/functional-design-questions.md`.

No question was needed: NFR6 sets the bounds (28,000-character payload, 50 messages) and Q1-Q7 settled the rest.

| ID | Requirement | Verification |
|---|---|---|
| NFR6.5 | Memory per session is bounded: 50 messages of which each tool result is at most about 4,000 characters, plus a summary of at most 2,000 characters; with the existing 200-session cap the agent histories stay under about 50 MB in the worst case | Calculation recorded; history and summary bounds tested (NFR6.2, NFR6.3, BR2.2) |
| NFR6.6 | Concurrent first messages for one restarted session rebuild it once (BR3.6); different sessions rebuild in parallel | Test: two simultaneous first messages; one rebuild, both turns handled |
