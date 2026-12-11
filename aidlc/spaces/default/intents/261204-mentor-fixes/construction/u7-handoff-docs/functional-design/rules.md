# Business Rules: u7-handoff-docs

Sources: `inception/units-generation/unit-of-work.md` (U7), `inception/requirements-analysis/requirements.md` (FR2.1, FR8.3, FR9.1-FR9.3, FR10.1-FR10.4), team.md (Deployment: cloud plan only, no live deploy), the u4 and u5 known limits recorded in their NFR documents.

No questions were needed: the requirements fix each document's content, and team.md fixes that the cloud plan is written with no live deploy. There is no `components.md`; the existing `support-agent/docs/` tree is the domain design.

```yaml
rules:
  - id: BR1.1
    statement: The root README.md gives a folder map of FDE_new/ and names the layout pattern it follows.
    category: constraint
    applies_to: [HandoffDoc]
    trigger: docs written
    logic: README lists aidlc/, support-agent/ (backend, frontend with its src/ subfolders api, hooks, components, pages, theme, infra, docs, scripts) and .github/ with one line each and cites the pattern from the research note
    violation: a newcomer cannot find their way (FR2.1)
    source: [FR2.1]
  - id: BR2.1
    statement: Hand-off docs cover clean-machine setup, architecture overview, troubleshooting with at least 5 start-up failures, and operations (reset, kb-sync, operator mode, logs); stale SETUP/RAG_SETUP/AGENT_SETUP guides are merged into them and removed.
    category: constraint
    applies_to: [HandoffDoc]
    trigger: docs written
    logic: each topic has its own section or file; troubleshooting has at least 5 numbered start-up failures; the stale guides no longer exist (docs test asserts their absence); no two docs give conflicting setup steps
    violation: stale or missing hand-off steps (FR9.1)
    source: [FR9.1]
  - id: BR2.2
    statement: docs/api-contract.md documents every registered route with method, path, access (public/operator), request, response and errors, and a contract test fails if a registered route is missing from it.
    category: validation
    applies_to: [RouteEntry]
    trigger: backend test run
    logic: test lists app.routes (excluding docs routes) and asserts each "METHOD /path" appears in api-contract.md
    violation: undocumented endpoints (FR9.1)
    source: [FR9.1]
  - id: BR3.1
    statement: The cloud deployment plan names platform and services, environment matrix, secrets handling, database migration, MCP server hosting, knowledge-base sync (kb-sync), cost estimate and rollback, with no live deploy.
    category: constraint
    applies_to: [HandoffDoc]
    trigger: docs written
    logic: one file docs/cloud-deployment-plan.md with each named section; production behind manual approval and smoke check on /health/ready (team.md)
    violation: mentor #20 stays open (FR9.2)
    source: [FR9.2]
  - id: BR4.1
    statement: The production-readiness doc lists each POC-to-production item with status and proof, plus known limits - the demo customer picker (FR8.3), and from u4/u5 no rate limiting on operator and status routes, port 8000 published in Compose, plain HTTP, token length not hidden, a single replica (in-memory session cache and locks), and the coverage-tool gap on untracked files; the items include at least the examples FR9.3 names.
    category: constraint
    applies_to: [HandoffDoc]
    trigger: docs written
    logic: a table of item, status (done/partial/not done), proof (test or doc); a Known limits section
    violation: production gaps hidden (FR9.3, FR8.3)
    source: [FR9.3, FR8.3]
  - id: BR5.1
    statement: A vision and problem statement, a research note on project structure and 3-5 competitors, and a how-we-build doc exist, each answering the questions its requirement lists.
    category: constraint
    applies_to: [HandoffDoc]
    trigger: docs written
    logic: vision has who, problem, measurable success, out of scope; research covers 2-3 open-source layouts and 3-5 competitors from general knowledge (no web, to save tokens) and says so; how-we-build explains aidlc/ records, approvals, reviews, where code goes, and the local check
    violation: mentors' process issues stay open (FR10.1-FR10.3)
    source: [FR10.1, FR10.2, FR10.3]
  - id: BR6.1
    statement: docs/mentor-issues-checklist.md lists all 26 issues exactly once with requirement, change, proof and status, filled from the U1-U6 code summaries.
    category: validation
    applies_to: [ChecklistRow]
    trigger: docs written and the docs test run
    logic: a test parses the table and asserts issues 1-26 appear once each with non-empty requirement and proof, and that every proof naming a test file (path::test) points to a file that exists
    violation: an issue claimed fixed without proof (FR10.4)
    source: [FR10.4]
  - id: BR7.1
    statement: Every file or folder path a doc names exists (the existing docs-path check passes on the new docs).
    category: validation
    applies_to: [HandoffDoc]
    trigger: local check
    logic: run the docs-path check after writing; fix any broken path
    violation: docs point at missing files (FR9.4)
    source: [FR9.4]
```

## Summary

| ID | Rule | Source |
|---|---|---|
| BR1.1 | Root README folder map | FR2.1 |
| BR2.1 | Hand-off docs, stale guides merged | FR9.1 |
| BR2.2 | Every route documented, contract test | FR9.1 |
| BR3.1 | Cloud plan, no live deploy | FR9.2 |
| BR4.1 | Production readiness + known limits | FR9.3, FR8.3 |
| BR5.1 | Vision, research, how we build | FR10.1-FR10.3 |
| BR6.1 | 26-issue checklist with proof, checked by a test | FR10.4 |
| BR7.1 | Docs-path check passes | FR9.4 |
