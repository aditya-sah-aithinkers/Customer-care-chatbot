# Functional Specification: u7-handoff-docs

Sources: `inception/units-generation/unit-of-work.md` (U7), `inception/requirements-analysis/requirements.md` (FR2.1, FR8.3, FR9.1-FR9.3, FR10.1-FR10.4), team.md (Deployment: cloud plan only, no live deploy), the u4 and u5 known limits recorded in their NFR documents.

No questions were needed: the requirements fix each document's content, and team.md fixes that the cloud plan is written with no live deploy. There is no `components.md`; the existing `support-agent/docs/` tree is the domain design.

Boundary: documentation plus two small backend tests (contract coverage, checklist completeness). No production code, API, flow or MCP change.

## W1. Write the documents

| Doc | Path | Rules |
|---|---|---|
| Root README | `README.md` (FDE_new) | BR1.1 |
| Setup, architecture, troubleshooting, operations | `support-agent/docs/` (merging and removing stale SETUP/RAG_SETUP/AGENT_SETUP) | BR2.1 |
| API contract | `support-agent/docs/api-contract.md` | BR2.2 |
| Cloud plan | `support-agent/docs/cloud-deployment-plan.md` | BR3.1 |
| Production readiness | `support-agent/docs/production-readiness.md` | BR4.1 |
| Vision, research, how we build | `support-agent/docs/vision.md`, `docs/research/project-structure-and-competitors.md`, `docs/how-we-build.md` | BR5.1 |
| Checklist | `support-agent/docs/mentor-issues-checklist.md` | BR6.1 |

## W2. Check them

1. Contract test: every registered route appears in `api-contract.md` (BR2.2).
2. Checklist test: issues 1-26 once each with requirement and proof (BR6.1).
3. Docs-path check passes (BR7.1).

```mermaid
flowchart LR
    A[U1-U6 code summaries] --> B[Write docs]
    B --> C[Contract test]
    B --> D[Checklist test]
    B --> E[Docs-path check]
```
Text version: the code summaries from U1-U6 feed the documents; three checks then prove the routes, the checklist and the paths.

## Entity relationships (derived from `entities.md`)

```mermaid
erDiagram
    HandoffDoc ||--o{ RouteEntry : "api-contract lists"
    HandoffDoc ||--o{ ChecklistRow : "checklist lists"
```

## Rules summary (derived from `rules.md`)

| Workflow | Rules |
|---|---|
| W1 Write | BR1.1, BR2.1, BR3.1, BR4.1, BR5.1, BR6.1 |
| W2 Check | BR2.2, BR6.1, BR7.1 |

## Acceptance scenarios

| Scenario | Expected | Covers |
|---|---|---|
| A route is added without a doc entry | Contract test fails naming it | FR9.1 |
| Checklist missing issue 12 | Checklist test fails naming 12 | FR10.4 |
| A doc names a missing file | Docs-path check fails | FR9.4 |
| Reviewer reads production-readiness | Demo picker and u4/u5 limits listed | FR8.3, FR9.3 |
| Reviewer reads cloud plan | All named sections present, no deploy | FR9.2 |
