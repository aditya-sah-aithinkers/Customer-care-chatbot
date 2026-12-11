# Code Generation Plan: folder structure refactor

## Summary

- Builds: a cleaner folder layout with the same behaviour; backend commands change from `python rag/ingest.py` to `python -m rag.ingest`, including that hint inside the knowledge server's error text
- Touches: backend/{rag,mcp_server,db,agent,tests}, scripts/, frontend/src, .dockerignore, docs and agent rules (all under support-agent/)
- Tests: one new layout test file (about 8 tests, test-first); every existing test must still pass with the same count

## Source

Requirements: `../../inception/requirements-analysis/requirements.md`. Code facts: `aidlc/spaces/default/codekb/FDE_new/code-structure.md`. No user stories in this scope, so steps map to requirements. Paths are relative to `support-agent/`.

## Testing Contract

```json
{
  "version": 1,
  "methodology": "tdd",
  "source": "team",
  "ordering": "For every behaviour change or bug fix, in backend and frontend alike, we write a failing test that shows the problem, run it and see it fail, write the smallest code that makes it pass, then refactor with the suite green.",
  "scope": "refactor",
  "test_strategy": "minimal",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "- **Methodology**: tdd\n- **Methodology evidence**: We require the superpowers test-driven-development skill during Code Generation and systematic debugging (reproduce with a failing test first) for any bug. The backend already has a 10-module pytest suite with scripted-LLM, concurrency and RAG tests (code-quality-assessment); for the frontend we add Vitest and React Testing Library and build new UI components test-first (Q5).\n- **Ordering**: For every behaviour change or bug fix, in backend and frontend alike, we write a failing test that shows the problem, run it and see it fail, write the smallest code that makes it pass, then refactor with the suite green.\n- Coverage: 80% line coverage is enforced on new and changed code (Q6), measured with `pytest-cov` for the backend and Vitest coverage for the frontend, and checked by the local check script before every squash-merge and again in CI.\n- Frontend test tooling: Vitest + React Testing Library, added before any frontend behaviour change (Q5).\n- Brownfield baseline: before changing code we run the existing backend suite (`pytest -q`, needs Postgres) and the frontend `npm run typecheck` + `npm run build`, and record the result.\n- Every mentor issue has at least one test (or, where a test is not meaningful, such as documentation, a recorded verification step) named in the issue -> change -> test checklist.\n- Each test file covers the happy path and at least two error or edge cases.\n- We keep `tests/test_rag.py::test_retrieval_works_after_source_files_removed` passing and strengthen it so it really removes the source files and checks an agent answer (code-quality-assessment M16/TD6).\n- Retrieval changes also run `rag/eval_retrieval.py --verbose` (`support-agent/AGENTS.md`).\n- Coverage floors and quality targets are never weakened to make a step pass."
    }
  ],
  "obligations": {
    "strategy": "minimal",
    "strategy_volume": [
      "One verifiable test per requirement at the narrowest effective level.",
      "At least one happy-path unit test per component.",
      "Unit tests are the default; a bugfix/security scope floor may require an integration or E2E regression when that is the narrowest level that reproduces the defect."
    ],
    "scope_floor": [
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "tdd",
    "runner_step": "Verify the existing test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Verify the existing test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - Red: write the failing tests and record the failing command output.",
      "Data model / database behavior - Green: implement only enough behavior to pass.",
      "Data model / database behavior - Refactor: improve the implementation while tests stay green.",
      "Repository / data access - Red: write the failing tests and record the failing command output.",
      "Repository / data access - Green: implement only enough behavior to pass.",
      "Repository / data access - Refactor: improve the implementation while tests stay green.",
      "Business logic - Red: write the failing tests and record the failing command output.",
      "Business logic - Green: implement only enough behavior to pass.",
      "Business logic - Refactor: improve the implementation while tests stay green.",
      "API / endpoint - Red: write the failing tests and record the failing command output.",
      "API / endpoint - Green: implement only enough behavior to pass.",
      "API / endpoint - Refactor: improve the implementation while tests stay green.",
      "Frontend behavior - Red: write the failing tests and record the failing command output.",
      "Frontend behavior - Green: implement only enough behavior to pass.",
      "Frontend behavior - Refactor: improve the implementation while tests stay green.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:135dcce70518fffebdb62657022a9319974503e0b57de42564f71e713fca3a3a",
  "contract_sha256": "sha256:387967e1bedc75ab54204402a7554b976f83be0d2c3fa32aaf15c79c465d0d2a"
}
```

## Steps

No data model, repository, business-logic or API behaviour changes, so those Red/Green layers do not apply. The test-first cycle below is for the layout itself.

- [x] Step 1 (FR1.2): Record the baseline: backend tests (passed, failed, skipped), frontend type check, tests and build, and `eval_retrieval.py --verbose` scores. If anything already fails, stop and ask.
- [x] Step 2 (FR1.1): Commit the staged restructure on `main`, locally, no push, with `.env` excluded. The commit hook runs the full check; if it refuses, stop and ask rather than skip it.
- [x] Step 3 (FR5): Move all of `backend/tests/repo/` to `scripts/tests/`; set pytest `testpaths` and `pythonpath` so they still run and need no `sys.path` edits; update the checklist paths. Confirm the same test count.
- [x] Step 4: Confirm the unit test command in `unit-test-instructions.md` runs.
- [x] Step 5 (Red): Write `scripts/tests/test_layout.py` for the target layout and see it fail.
- [x] Step 6 (FR2): Add `.dockerignore`.
- [x] Step 7 (FR3): Move `retriever.py`, `chunker.py`, `embedder.py` to `backend/rag/`.
- [x] Step 8 (FR4.1-FR4.3): Add `__init__.py` to `rag/`, `mcp_server/`, `db/`, `app/services/`; use package imports; start MCP servers with `-m` in `servers.json`; remove every `sys.path` edit in `backend/`; update tests that patch or assert the old names.
- [x] Step 9 (FR4.4): Change script runs to `python -m` in `task.sh`, `docker-compose.yml`, the operator reset, the knowledge server hint and the docs.
- [x] Step 10 (FR6): Move `components/modals/` to `components/operator/` and `src/a11y.test.tsx` to `src/test/`.
- [x] Step 11 (Refactor, FR8): Update check lists, `.claude/rules/` globs, and every remaining old path.
- [x] Step 12 (FR7, FR8): Update docs and README; add the one line to `docs/ai-dlc/work-plan.md`.
- [x] Step 13 (NFR2, NFR3): Run the full local check; compare test counts and retrieval scores with Step 1.
- [x] Step 14 (NFR4, FR4.3): `docker compose up --build`, check `/health/ready`, ask one scripted chat question.
- [x] Step 15: Write `code-summary.md` and `traceability.json`.

## Kept the same

HTTP routes and payloads, MCP tool names, inputs and results, and the Triage, Policy, Checker flow (NFR1). The only visible text change is the ingest command hint (Step 9). No new dependency, no push (NFR5).
