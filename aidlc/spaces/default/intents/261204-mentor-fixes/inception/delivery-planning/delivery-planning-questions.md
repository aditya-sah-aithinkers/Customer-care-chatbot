# Delivery Planning Questions

A **Bolt** is one build pass over a piece of the work (design, tests, code, build and test) that ends in something that runs and is merged into `main`. Units of work and their dependencies were approved in Units Generation (`unit-of-work-dependency.md`): u1-walking-skeleton → u2-quality-gates → {u3-knowledge-base, u4-context-and-resilience, u5-operator-security}; u5 → u6-chat-ui; {u3, u4, u6} → u7-handoff-docs.

Already settled by your earlier answers, so not asked again: the **walking skeleton** (the smallest working end-to-end slice, u1) is built first and shown to you before anything else (team.md); the quality gates come straight after it (Units Q3); units with no dependency between them may be built side by side (Units Q2).

Checked on this machine: Docker 29.1 with Compose v5, Python 3.11.9 and Node 24 are installed, and `support-agent/.env` has an LLM provider set with Gemini and Groq keys present (values not read).

## Q1. [Delivery lead] After the skeleton and quality gates, what should come next?

A. Visible-first: operator security, then the chat UI (the mentor's first-impression and POC issues #16-#18, #21), then the knowledge base and context management, then the docs (Recommended)
B. Risk-first: knowledge base and context management first (they change answer behaviour and sessions, the least certain work), then operator security and UI, then docs
C. A WSJF-style score (Weighted Shortest Job First: value + urgency + risk reduction, divided by size) per unit, highest first
X. Other (please specify)

[Answer]: A. Visible-first: operator security, chat UI, knowledge base, context, docs

## Q2. [Delivery lead] How big should one Bolt be?

A. One unit per Bolt: 7 Bolts, each merged into `main` on its own after the local check (Recommended)
B. Bundle related units: e.g. knowledge base + context management in one Bolt, operator security + chat UI in one Bolt (5 Bolts)
X. Other (please specify)

[Answer]: A. One unit per Bolt (7 Bolts)

## Q3. [Delivery lead] Should Bolts actually run side by side, or one after another?
The units allow some parallel work, but the reviewer noted that u4 and u5 both edit `docs/api-contract.md`, `backend/app/schemas.py` and the API wiring, so parallel copies would need merging care.

A. One after another: each unit's design, code and test finish and merge before the next starts; simplest to review and no merge conflicts (Recommended)
B. Side by side where the graph allows: u3, u4 and u5 built in separate copies at once, merged one by one with a rebase and re-run of the check
X. Other (please specify)

[Answer]: A. One after another (serial)

## Q4. [Delivery lead] What worries you most, so we tackle it early?

A. The demo failing in front of the mentor: Compose start-up, MCP servers and grounded answers must be rock solid (the skeleton already goes first) (Recommended)
B. Running out of time: keep each Bolt small and land the visible fixes early
C. LLM cost or rate limits during development and the skeleton check
X. Other (please specify)

[Answer]: A. Demo failing: Compose start-up, MCP servers and grounded answers must be rock solid
