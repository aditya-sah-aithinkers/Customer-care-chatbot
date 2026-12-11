# Requirement-to-Unit Map

User Stories was skipped, so rows are keyed by requirement ID (`FR{n}.{m}`), plus the NFRs. Every unit named on a row implements part of that requirement and traces its acceptance criteria in its Functional Design.

| Requirement | Unit ID | Directory | Note |
|---|---|---|---|
| FR1.1 | U2 | u2-quality-gates | Architecture test |
| FR1.2 | U2 | u2-quality-gates | File-size check |
| FR1.3 | U2 | u2-quality-gates | Real typecheck, clean build |
| FR1.4 | U2; U6 | u2-quality-gates; u6-chat-ui | U2: "fetch only in api/hooks" architecture rule; U6: component-hierarchy tests |
| FR2.1 | U7 | u7-handoff-docs | Root README folder map |
| FR2.2 | U2 | u2-quality-gates | CI at repo root |
| FR3.1 | U1 | u1-walking-skeleton | Compose init services |
| FR3.2 | U2; U3 | u2-quality-gates; u3-knowledge-base | U2: task runner; U3: the `kb-sync` command its target calls |
| FR4.1 | U3 | u3-knowledge-base | Answers survive file removal and Reset |
| FR4.2 | U3 | u3-knowledge-base | Explicit `kb-sync` |
| FR4.3 | U3 | u3-knowledge-base | Sync report |
| FR5.1 | U1 | u1-walking-skeleton | Backend root path fix |
| FR5.2 | U1 | u1-walking-skeleton | Visible MCP failures, honest readiness |
| FR5.3 | U3 | u3-knowledge-base | Reset path and honest result |
| FR5.4 | U6 | u6-chat-ui | Knowledge-tab field fix |
| FR5.5 | U4 | u4-context-and-resilience | Swallowed exceptions logged |
| FR6.1 | U4 | u4-context-and-resilience | Bounded history |
| FR6.2 | U4 | u4-context-and-resilience | Richer summary |
| FR6.3 | U4; U6 | u4-context-and-resilience; u6-chat-ui | U4: rebuild and error; U6: frontend starts a new session on "session not found" |
| FR6.4 | U2 | u2-quality-gates | `.claudeignore`, CLAUDE.md limit |
| FR7.1 | U6 | u6-chat-ui | /impeccable critique first |
| FR7.2 | U6 | u6-chat-ui | Design research note |
| FR7.3 | U6 | u6-chat-ui | Customer view first, operator mode |
| FR7.4 | U6 | u6-chat-ui | Typeface loads |
| FR7.5 | U6 | u6-chat-ui | Keyboard and WCAG AA tests |
| FR8.1 | U5 | u5-operator-security | Operator mode and token |
| FR8.2 | U5 | u5-operator-security | Proxy blocks operator endpoints |
| FR8.3 | U7 | u7-handoff-docs | Demo sign-in documented as known limit |
| FR9.1 | U7 | u7-handoff-docs | Hand-off docs, full API contract |
| FR9.2 | U7 | u7-handoff-docs | Cloud deployment plan |
| FR9.3 | U7 | u7-handoff-docs | Production-readiness doc |
| FR9.4 | U2 | u2-quality-gates | Docs-path check |
| FR10.1 | U7 | u7-handoff-docs | Vision |
| FR10.2 | U7 | u7-handoff-docs | Research note |
| FR10.3 | U7 | u7-handoff-docs | "How we build" doc |
| FR10.4 | U7 | u7-handoff-docs | Mentor-issue checklist |
| FR11.1 | U2 | u2-quality-gates | Check script + hook + CI |
| FR11.2 | U2 | u2-quality-gates | Ruff, ESLint, Prettier |
| FR11.3 | U2 | u2-quality-gates | Coverage gate |
| FR11.4 | U2 | u2-quality-gates | Lock files |
| FR11.5 | U2 | u2-quality-gates | Vitest + RTL |
| FR11.6 | U1 | u1-walking-skeleton | Skeleton check |
| NFR1 | U2 | u2-quality-gates | Enforced for U3-U7 |
| NFR2 | U2 | u2-quality-gates | File-size limits |
| NFR3 | U6 | u6-chat-ui | WCAG 2.1 AA |
| NFR4 | U1 | u1-walking-skeleton | Readiness timing and 503 |
| NFR5 | U5 | u5-operator-security | Token rules |
| NFR6 | U4 | u4-context-and-resilience | Payload and history bounds |
| NFR7 | U2 | u2-quality-gates | Clean-checkout reproducibility |
| NFR8 | U1 | u1-walking-skeleton | Start-up time |
| NFR9 | U4; U1 | u4-context-and-resilience; u1-walking-skeleton | U4: swallowed exceptions; U1: start-up and health logs |

Reached through: `existing: the chat web app and API in support-agent/` for customer and operator behaviour; `interface` for the developer tooling in U2 (check script, hook, task runner) and the docs in U7.

## Cross-Cutting Rows

- FR1.4, FR3.2, FR6.3 and NFR9 span two units each, as noted.
- NFR1 (80% coverage on new and changed code) applies to every unit merged after U2.
- The mentor-issue checklist (FR10.4) is written in U7, but each unit's Build and Test records the test names that prove its issues, so U7 copies proof, not guesses.

## Implementation Order Within Each Unit

- **U1:** reproduce the path bug with a failing test → fix path → MCP failure status and 503 readiness → Compose init services → skeleton check.
- **U2:** typecheck and `vite-env.d.ts` → lock files → Vitest + RTL → Ruff/ESLint/Prettier → architecture, file-size, CLAUDE.md and docs-path checks → coverage → check script + hook → task runner → CI move.
- **U3:** failing "files removed + Reset" test → non-pruning ingest → Reset fix → `kb-sync` with guard and report → after-sync test → retrieval eval.
- **U4:** failing bound test → history bound and tool-pair grouping → summary facts → session rebuild and "session not found" (contract first) → exception logging.
- **U5:** settings and token validation → 404/401 dependency on operator endpoints → status endpoint (contract first) → nginx rule and test.
- **U6:** /impeccable critique → research note → component tests for the current hierarchy → operator-mode gating → Knowledge-tab fix → typography → session-not-found handling → accessibility tests.
- **U7:** checklist skeleton → README folder map → API contract + contract test → setup, troubleshooting, operations → readiness doc → deployment plan → vision, research, "how we build" → final checklist pass.

## Coverage Check

All 42 FR sub-requirements and all 9 NFRs are assigned. Every unit has rows: U1 (FR3.1, FR5.1, FR5.2, FR11.6, NFR4, NFR8, NFR9), U2 (16 rows), U3 (FR3.2, FR4.1-FR4.3, FR5.3), U4 (FR5.5, FR6.1-FR6.3, NFR6, NFR9), U5 (FR8.1, FR8.2, NFR5), U6 (FR1.4, FR5.4, FR6.3, FR7.1-FR7.5, NFR3), U7 (FR2.1, FR8.3, FR9.1-FR9.3, FR10.1-FR10.4).
