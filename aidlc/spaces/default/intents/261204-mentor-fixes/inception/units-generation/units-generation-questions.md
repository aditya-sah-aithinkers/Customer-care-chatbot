# Units Generation Questions

Domain Design was skipped in this plan, so these units are cut from the requirements (FR1-FR11, NFR1-NFR9) and the code knowledge base (`aidlc/spaces/default/codekb/FDE_new/`). The app stays one Docker Compose deployment; the units are slices of work on it, not separate services.

Draft decomposition the questions refer to (each unit lists its requirements):

| Unit | Kind | What it delivers | Requirements |
|---|---|---|---|
| u1-walking-skeleton | service | Backend root fix, all five MCP servers start, honest `/health/ready`, Compose init services (migrate, seed, first-run ingest), scripted end-to-end chat check | FR5.1, FR5.2, FR3.1, FR11.6, NFR4, NFR8 |
| u2-quality-gates | packaging | Local check script + git hook, Ruff/ESLint/Prettier, lock files, Vitest + RTL setup, real typecheck, architecture and file-size tests, CLAUDE.md limit and `.claudeignore`, docs-path check, task runner, CI moved to the repo root | FR1.1-FR1.3, FR2.2, FR3.2, FR6.4, FR9.4, FR11.1-FR11.5, NFR1, NFR2, NFR7 |
| u3-knowledge-base | service | `kb-sync` (add, re-index, prune with confirmation), ingest never prunes by default, Reset leaves the KB alone and reports failures honestly, the strengthened "files removed" test | FR4.1-FR4.3, FR5.3 |
| u4-context-and-resilience | service | Bounded Policy-agent history, richer summary, session rebuild from `chat_turns`, swallowed exceptions logged | FR6.1-FR6.3, FR5.5, NFR6, NFR9 |
| u5-operator-security | service | Operator mode + token on operator endpoints, nginx proxy blocks them | FR8.1, FR8.2, NFR5 |
| u6-chat-ui | ui | /impeccable critique, design research note, customer-first first screen, operator mode in the UI, font loading, Knowledge-tab field fix, component and accessibility tests | FR7.1-FR7.5, FR1.4, FR5.4, NFR3 |
| u7-handoff-docs | spec | Root README folder map, hand-off docs, API contract complete, cloud deployment plan, production-readiness doc, vision, research note, "how we build", mentor-issue checklist | FR2.1, FR8.3, FR9.1-FR9.3, FR10.1-FR10.4 |

## Q1. [Architect] How should the work be cut into units?

A. By concern, as in the draft above: 7 units, the walking skeleton first, each unit closing a group of mentor issues (Recommended)
B. Coarser: 4 units (skeleton; quality gates; backend fixes = knowledge base + context + operator security; UI + docs)
C. Finer: one unit per requirement group FR1-FR11 (11 units)
X. Other (please specify)

[Answer]: A. 7 units by concern, walking skeleton first

## Q2. [Architect] After the walking skeleton is approved, may units with no dependency between them be built at the same time?
Example: knowledge base, context management and operator security touch different backend files and could be built side by side, each in its own copy of the project.

A. Allow it where the dependency graph permits; Delivery Planning still decides the actual order (Recommended)
B. Strictly one unit at a time, each merged before the next starts
X. Other (please specify)

[Answer]: A. Parallel building allowed where the dependency graph permits; Delivery Planning decides the order

## Q3. [Architect] Where should the quality gates sit in the dependency graph?
The check script runs every other unit's tests, so the order affects when later units are held to lint, coverage and file-size limits.

A. Quality gates depend only on the skeleton, and every later unit depends on them: from the second unit on, every merge passes the full local check (Recommended)
B. Quality gates come last, after all fixes: earlier units merge with only the existing tests
X. Other (please specify)

[Answer]: A. Quality gates depend only on the skeleton; every later unit depends on them

## Q4. [Architect] The UI unit needs operator mode from the backend (FR7.3 hides operator tools unless operator mode is on with a valid token). How should the two connect?

A. The chat UI depends on operator security: the backend defines operator mode and the token check first, the UI reads `GET /api/operator/status` and sends the token the operator enters (kept in session storage, never in the build) (Recommended)
B. Build them independently: the UI uses a build-time flag for operator mode, and the backend token is only checked server-side
X. Other (please specify)

[Answer]: A. Chat UI depends on operator security; GET /api/operator/status, token in session storage
