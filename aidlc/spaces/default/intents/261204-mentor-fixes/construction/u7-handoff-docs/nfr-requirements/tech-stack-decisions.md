# Tech Stack Decisions: u7-handoff-docs

Sources: `inception/requirements-analysis/requirements.md` (NFR1, NFR5, NFR7), `construction/u7-handoff-docs/functional-design/rules.md` (BR1.1-BR7.1).

No questions were needed. This unit is documentation plus two backend tests, so only the security, reproducibility and test-quality NFRs apply.

| ID | Area | Choice | Rationale |
|---|---|---|---|
| NFR7.10 | Docs format | Markdown, with Mermaid diagrams and a text fallback | Renders on GitHub; no new tool |
| NFR7.11 | Doc checks | pytest tests in `backend/tests/test_docs.py` (contract coverage, checklist completeness and that each proof's test file exists, stale guides absent, secret scan), plus the existing docs-path check | They run in the existing local check and CI |
| NFR1.10 | Test quality | Each new test file covers the happy path and at least 2 failure cases, using temporary fixture docs | team.md |
| NFR7.12 | Cloud plan target | A container platform chosen in the plan itself, with at least two rejected alternatives listed | Inception rule: at least two alternatives |

## Rejected
- A docs site generator (MkDocs): adds tooling and tokens for no requirement.
