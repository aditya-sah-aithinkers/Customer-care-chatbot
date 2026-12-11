# Code Generation Plan: u7-handoff-docs

## Summary

- **Builds:**
  - hand-off docs: a root README with a folder map, setup, architecture, troubleshooting and operations;
  - the full API contract;
  - a cloud deployment plan, with no live deploy;
  - production readiness and known limits;
  - vision, research and how-we-build docs;
  - the 26-issue mentor checklist with proof for each issue.
- **Checks:** a new `backend/tests/test_docs.py` covers:
  - every route is documented;
  - the checklist is complete, and every test file it names exists;
  - the stale guides are gone;
  - no secrets appear in the docs;
  - the operations guide and cloud plan contain their required content.
- **Touches:**
  - `README.md` at the workspace root;
  - in `support-agent/docs/`: `setup.md`, `architecture.md`, `troubleshooting.md`, `operations.md`, `api-contract.md`, `cloud-deployment-plan.md`, `production-readiness.md`, `vision.md`, `research/project-structure-and-competitors.md`, `how-we-build.md`, `mentor-issues-checklist.md`;
  - the stale `SETUP`/`RAG_SETUP`/`AGENT_SETUP` guides, which are removed after merging;
  - `backend/tests/test_docs.py`;
  - `docs/ai-dlc/work-plan.md`.
- **Tests:** about 12 new pytest tests. No production code changes.
- **Not changed:** the backend app code, the API, the Triage -> Policy -> Checker flow, the MCP tools and the frontend.
- **Saving the person's usage:** the docs are concise, and the research and competitor notes come from general knowledge. Only `test_docs.py` and the docs-path check run here. The full check and `verify.sh` run once, at Build and Test.

Traceability:
- FR2.1 (BR1.1)
- FR8.3 and FR9.3 (BR4.1)
- FR9.1 (BR2.1, BR2.2)
- FR9.2 (BR3.1)
- FR9.4 (BR7.1)
- FR10.1-FR10.3 (BR5.1)
- FR10.4 (BR6.1)
- NFR1.10, NFR5.30-NFR5.32 and NFR7.10-NFR7.12

## Steps

### Step 1: Baseline and runner
- [x] Find the stale guides and list them.
- [x] Confirm that `pytest backend/tests/test_docs.py` runs, using the command in `unit-test-instructions.md`.

### Step 2: Doc checks first (Red)
- [x] Write `backend/tests/test_docs.py`. It must fail against today's docs:
  - every route in `app.routes`, except the docs routes, appears as `METHOD /path` in `api-contract.md` (BR2.2);
  - the checklist has issues 1-26 exactly once, each with a requirement and a proof, and every `file::test` proof points to a file that exists (BR6.1);
  - the stale guides do not exist (BR2.1);
  - no doc matches the secret patterns (NFR5.30);
  - the operations guide names `OPERATOR_MODE`, `32`, `Bearer`, `docker-compose.operator.yml` and `nginx.local.conf` (NFR5.31);
  - the cloud plan has `Secrets` and `Rollback` sections and mentions `approval` (NFR5.32).
- [x] Each check has a happy-path case and two failure cases, run against temporary fixture docs.
- [x] Run the tests and see them fail.

### Step 3: Write the docs (Green)
- [x] Write the root `README.md` with the folder map and the layout pattern (BR1.1).
- [x] Write `setup.md`, `architecture.md`, `troubleshooting.md` (at least 5 numbered start-up failures) and `operations.md` (reset, kb-sync, operator mode, logs). Merge the stale guides into them, then delete the stale guides (BR2.1).
- [x] Complete `api-contract.md` for every route, with its access level (BR2.2).
- [x] Write `cloud-deployment-plan.md`. It covers the platform with at least two rejected alternatives, services, the environment matrix, secrets, migrations, MCP server hosting, kb-sync, cost, rollback, and production behind manual approval (BR3.1).
- [x] Write `production-readiness.md`: each item with its status and proof, and the known limits:
  - the demo customer picker;
  - no rate limiting on the operator and status routes;
  - port 8000 is published;
  - plain HTTP;
  - the token length is not hidden;
  - a single replica;
  - the coverage tool misses untracked files (BR4.1).
- [x] Write `vision.md`, `research/project-structure-and-competitors.md` and `how-we-build.md` (BR5.1).
- [x] Write `mentor-issues-checklist.md`, filled from the U1-U6 code summaries (BR6.1).
- [x] Run `test_docs.py` and the docs-path check. Both must be green (BR7.1).

### Step 4: Records
- [x] Update `docs/ai-dlc/work-plan.md`.
- [x] Write `code-summary.md`, `source-manifest.json` (explicit paths only) and `traceability.json`.

## Testing Contract

```json
{
  "version": 1,
  "methodology": "tdd",
  "source": "team",
  "ordering": "For every behaviour change or bug fix, in backend and frontend alike, we write a failing test that shows the problem, run it and see it fail, write the smallest code that makes it pass, then refactor with the suite green.",
  "scope": "classic",
  "test_strategy": "standard",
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
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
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
  "input_sha256": "sha256:c4a0f0dfd658f20e39dbaaad4a2064c9a8a4e96ea6e5dd08e49497581c9ddaca",
  "contract_sha256": "sha256:535ca86e51645c636eb8ce0776a9ba4f2dcd0d903558eeedde238c95156ab58f"
}
```

**Layers that do not apply:** data model, data access, business logic, API and frontend. No production code changes. The documentation layer is tested by `test_docs.py`: Red in Step 2, Green in Step 3.
