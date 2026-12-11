# Entities: u7-handoff-docs

Sources: `inception/units-generation/unit-of-work.md` (U7), `inception/requirements-analysis/requirements.md` (FR2.1, FR8.3, FR9.1-FR9.3, FR10.1-FR10.4), team.md (Deployment: cloud plan only, no live deploy), the u4 and u5 known limits recorded in their NFR documents.

No questions were needed: the requirements fix each document's content, and team.md fixes that the cloud plan is written with no live deploy. There is no `components.md`; the existing `support-agent/docs/` tree is the domain design.

```yaml
entities:
  - name: HandoffDoc
    description: One Markdown document in the repository that a new engineer or reviewer reads.
    attributes:
      - { name: path, type: string, required: true, constraints: "under FDE_new/ or support-agent/docs/; every file or folder it names exists (FR9.4 docs-path check)" }
      - { name: kind, type: enum, required: true, allowed: [readme, setup, architecture, troubleshooting, operations, api-contract, deploy-plan, production-readiness, vision, research, how-we-build, checklist] }
  - name: RouteEntry
    description: One registered backend route as documented in docs/api-contract.md.
    attributes:
      - { name: method, type: string, required: true }
      - { name: path, type: string, required: true }
      - { name: access, type: enum, required: true, allowed: [public, operator] }
  - name: ChecklistRow
    description: One mentor issue in docs/mentor-issues-checklist.md.
    attributes:
      - { name: issue, type: integer, required: true, constraints: "1-26, each exactly once" }
      - { name: requirement, type: string, required: true, constraints: "an FR/NFR id from requirements.md" }
      - { name: change, type: string, required: true }
      - { name: proof, type: string, required: true, constraints: "a test name (file::test) or a recorded verification step" }
      - { name: status, type: enum, required: true, allowed: [fixed, documented, recorded] }
```

## Summary

| Entity | Count |
|---|---|
| HandoffDoc | 12 kinds |
| RouteEntry | every route the FastAPI app registers |
| ChecklistRow | 26 |
