# Code generation plan: move support-agent/ to the top of the project

## Summary

- Builds: the app moves out of `support-agent/` to the top of the project, with the same behaviour and the same data
- Touches: every file in `support-agent/` (moved), git hooks, CI, scripts and their tests, docs, `README.md`, `.claude/rules/`, `team.md` paths
- Tests: about 10 new or changed tooling tests written first, plus the full existing suite and one real chat question

## Sources

- Requirements: `inception/requirements-analysis/requirements.md`, including review points R-01 to R-05, which this plan fixes.
- File-by-file inventory of what the move breaks: `inception/reverse-engineering/developer-scan.md`.
- There are no user stories; each step names the requirement it serves.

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

The data, repository, business, API and frontend layers have no behaviour change, so they get no Red/Green steps; the existing tests guard them. The Red/Green work is in the tooling: layout, checks, hooks and CI.

## Steps

- [x] Step 1: Record the baseline before changing anything (NFR2, NFR4, R-05). Run `bash support-agent/scripts/check.sh --full` and note passed and skipped counts and coverage. Note `docker volume ls`. With the database up, record the row count of every table in the `shop` database. Run `aidlc doctor` and keep its result.
- [x] Step 2: Verify the test runner and the command in `unit-test-instructions.md` before the first test change.
- [x] Step 3 (Red): In `scripts/tests/test_layout.py` add tests for the new shape (FR1, FR2.1, FR4.1, FR5): `frontend/`, `backend/`, `infra/`, `docs/`, `README.md` at the top; no `support-agent/` folder; Compose project name `support-agent`; `README.md` has a structure map; a search of tracked files outside `aidlc/` for `support-agent` returns only an allowed list (R-03). Run and record the failures.
- [x] Step 4 (Green): Add `name: support-agent` to `docker-compose.yml` while it is still in the old folder (FR2.1, FR2.2). Confirm with `docker compose config` that the project name is `support-agent`. No Compose command, hook or full check runs from the top before this.
- [x] Step 5: Move the tracked files with `git mv` (FR1.1): `AGENTS.md`, `CLAUDE.md`, `backend/`, `frontend/`, `infra/`, `docs/`, `scripts/`, both Compose files, `.dockerignore`, `.env.example`, `skills-lock.json`. Move the three app rule files into `.claude/rules/` (FR1.3). Nothing else in `.claude/` changes.
- [x] Step 6: Move `.env` and `.agents/` by hand without printing `.env`; `node_modules/` travels with `frontend/` (FR3.1).
- [x] Step 7 (Red): Change the tooling tests to expect the new layout (FR4.2, FR4.3): `test_ci_workflow.py`, `test_git_hooks.py`, `test_line_endings.py`, `test_docs.py`, `test_task_runner.py`, `test_check_claude_context.py`, `test_check_docs_paths.py`, `test_check_file_size.py`. The three modules that would skip get a guard that is true in this checkout. Add two tests for R-02: an over-long `.claude/CLAUDE.md` is still reported; the file-size check skips `.claude/` and `aidlc/` but still reports a long file in `scripts/`. Run and record the failures.
- [x] Step 8 (Green): Fix what the tests point at (FR4.1, FR4.2): `claude_context.py` and `docs_paths.py` use the top folder itself as the repository; `task.sh` no longer looks one folder up; `.githooks/pre-commit` and `pre-push`; `.github/workflows/ci.yml` (drop the `support-agent` working directory).
- [x] Step 9 (Green): Add `.claude/` and `aidlc/` to `scripts/checks/size-exclusions.txt` only (FR4.3, R-02). No size limit changes and no other check loses a file it checks today.
- [x] Step 10: Add `aidlc/`, `.git/`, `.github/` and `.githooks/` to `.dockerignore`, with its test in `test_layout.py`.
- [x] Step 11 (Refactor): Update path text in script messages, comments and variable names, with tests still green.
- [x] Step 12: Documentation (FR1.4, FR5): `README.md` with setup and a short structure map; `AGENTS.md`, `CLAUDE.md` and `docs/` paths; a dated note in `docs/research/project-structure-and-competitors.md` saying the keep-the-folder decision was reversed. Older checklist entries stay as history.
- [ ] Step 13: Build `.venv` at the top with `bash scripts/task.sh setup` (FR3.2). Then confirm `support-agent/` holds only the old `.venv`, caches and build output, and delete it (FR3.3, FR1.2).
- [ ] Step 14: Prove it (NFR1 to NFR5, R-01):
  1. `bash scripts/check.sh --full`; tests run must be at least the baseline, with no new skips and changed-line coverage at least 80%.
  2. `docker compose up -d --build --wait`; then, before any chat question, compare the row count of every table with Step 1.
  3. `bash scripts/verify.sh`, which includes the scripted chat question that must get a grounded answer.
  4. `docker volume ls` shows no new `fde_new` volumes.
  5. `aidlc doctor` gives the same result as in Step 1, which checks the new top-level `AGENTS.md` (R-05).
  6. `git status` shows no unintended changes, such as to `package-lock.json`.
- [ ] Step 15: Update the paths in `aidlc/spaces/default/memory/team.md`, rewording only the one CI sentence that said the workflow "moves from" the app folder (FR4.4, R-04). No rule changes.

## After the steps

- Commit locally once the checks and the approvals are done. Nothing is pushed.
- Way back: commit `4b1a1ee` is the restore point; `.env` moves back by hand.
- The unfinished `mentor-fixes` work keeps its old paths in its own records; they are left as history.
