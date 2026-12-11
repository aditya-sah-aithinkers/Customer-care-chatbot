# Unit Dependencies

A unit depends on every unit whose code or tests it needs to build or pass. Edges come from the answers to Q2-Q4 in `units-generation-questions.md`. This file describes topology only; Delivery Planning chooses the order.

## Dependency Graph

```mermaid
graph TD
    U1[u1-walking-skeleton] --> U2[u2-quality-gates]
    U2 --> U3[u3-knowledge-base]
    U2 --> U4[u4-context-and-resilience]
    U2 --> U5[u5-operator-security]
    U5 --> U6[u6-chat-ui]
    U3 --> U7[u7-handoff-docs]
    U4 --> U7
    U6 --> U7
```

Text version (arrow points from a unit to a unit that depends on it):
- u1-walking-skeleton → u2-quality-gates
- u2-quality-gates → u3-knowledge-base, u4-context-and-resilience, u5-operator-security
- u5-operator-security → u6-chat-ui
- u3-knowledge-base, u4-context-and-resilience, u6-chat-ui → u7-handoff-docs

## Edges and Reasons

| Unit | Depends on | Why |
|---|---|---|
| u1-walking-skeleton | (none) | Walking skeleton: the first integrated slice; runs on the existing code once the path and Compose init are fixed |
| u2-quality-gates | u1-walking-skeleton | The check script runs the backend suite and the skeleton check, which need MCP servers that start and a Compose stack that initialises itself (Q3) |
| u3-knowledge-base | u2-quality-gates | Merges through the full local check; fills in the task runner's `kb-sync` target (Q3) |
| u4-context-and-resilience | u2-quality-gates | Merges through the full local check and coverage gate (Q3) |
| u5-operator-security | u2-quality-gates | Merges through the full local check (Q3) |
| u6-chat-ui | u5-operator-security | The UI reads `GET /api/operator/status` and sends the operator token header that u5 defines (Q4); needs Vitest + RTL from u2 through u5 |
| u7-handoff-docs | u3-knowledge-base, u4-context-and-resilience, u6-chat-ui | Docs describe kb-sync, sessions, operator mode and the redesigned UI as built; the docs-path and contract checks run against finished code. u6 already brings u5, u2 and u1 |

```yaml
units:
  - name: u1-walking-skeleton
    kind: service
    depends_on: []
  - name: u2-quality-gates
    kind: packaging
    depends_on: [u1-walking-skeleton]
  - name: u3-knowledge-base
    kind: service
    depends_on: [u2-quality-gates]
  - name: u4-context-and-resilience
    kind: service
    depends_on: [u2-quality-gates]
  - name: u5-operator-security
    kind: service
    depends_on: [u2-quality-gates]
  - name: u6-chat-ui
    kind: ui
    depends_on: [u5-operator-security]
  - name: u7-handoff-docs
    kind: spec
    depends_on: [u3-knowledge-base, u4-context-and-resilience, u6-chat-ui]
```

## Integration Points

| Between | Integration | Shape |
|---|---|---|
| u1 → u2 | Skeleton check script | Called by the local check script and CI (CI runs it only when an LLM key is available) |
| u1 → u3 | Compose ingest-on-empty init service | u3 keeps it and makes plain ingest non-pruning |
| u2 → u3, u4, u5, u6 | Local check script, git hook, coverage gate, file-size and architecture tests | Every later unit must pass them to merge |
| u2 → u3 | Task runner `kb-sync` target | u2 adds the target; u3 provides the command it calls |
| u5 → u6 | `GET /api/operator/status`; operator token request header on operator endpoints | HTTP; added to `docs/api-contract.md` and `schemas.py` first |
| u4 → u6 | "session not found" error on the chat API | The frontend starts a new session on it (FR6.3) |
| u3, u4, u6 → u7 | Finished behaviour described in docs | Docs-path and API-contract checks |
| Shared data | `kb_chunks` (u1, u3), `chat_turns` (u4) | Postgres tables; no schema change to shop data |

u4 → u6 is a runtime contract, not a build dependency: u6's tests stub the chat API, so u6 does not need u4's code to pass. The frontend handling of "session not found" is built in u6 against the contract u4 writes into `docs/api-contract.md`.

## Parallel Development

- After u2: u3-knowledge-base, u4-context-and-resilience and u5-operator-security have no edges between them and can be built side by side (Q2).
- u6-chat-ui can run alongside u3 and u4 once u5 is merged.
- u7-handoff-docs waits for u3, u4 and u6.

Valid topological orders include u1, u2, u3, u4, u5, u6, u7 and u1, u2, u5, u6, u3, u4, u7; Delivery Planning picks one.

## Walking Skeleton

u1-walking-skeleton is the first unit in every topological order (its `depends_on` is empty and every other unit reaches it). It runs on its own: it fixes the start-up path and adds Compose init on top of the existing agents, MCP servers and frontend, so `docker compose up` plus the scripted chat question demonstrates the real end-to-end result before u2-u7 exist.
