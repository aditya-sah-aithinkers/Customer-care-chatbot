# Code Generation Plan: u2-quality-gates

## Summary

- Builds: hashed Python lock files, the structure checks for issues #1-#5 (architecture, file size, CLAUDE.md limit, docs paths), one `check.sh` used by git hooks and CI, the `task.sh` runner, Vitest + RTL + coverage, Ruff/ESLint/Prettier made blocking, changed-line coverage with diff-cover, CI at the repo root with report-only dependency audits
- Touches: new `backend/requirements.in`, `requirements-dev.in`, `requirements-dev.txt`; regenerated `backend/requirements.txt`; `backend/pyproject.toml`; `infra/backend.Dockerfile`, `infra/frontend.Dockerfile`; new `scripts/check.sh`, `scripts/task.sh`, `scripts/checks/*.py`, `scripts/checks/gates.conf`; new `.githooks/` (repo root); `frontend/package.json`, new `frontend/vitest.config.ts`, `eslint.config.js`, `.prettierrc.json`; new `.github/workflows/ci.yml` (repo root), deleted `support-agent/.github/workflows/ci.yml`; new `.claudeignore`; lint-only edits across `backend/` and `frontend/src/`; `README.md` (task targets and setup); `docs/ai-dlc/work-plan.md`
- Tests: 9 new pytest files (about 55 tests: unit tests for each check, integration tests that run the hooks and scripts in a temporary git repo) and 2 Vitest files (about 8 tests)

All paths are under `support-agent/` unless they start with `.githooks/`, `.github/`, `.claudeignore` or `aidlc/`. Not changed: app behaviour, the Triage → Policy → Checker flow, every MCP tool's inputs and outputs, every REST/SSE payload. Lint clean-up edits must not change behaviour; the existing backend suite and frontend build stay green after each one. Every behaviour of the new tooling is built TDD (Red → Green → Refactor) with the test-driven-development skill; every unexpected failure goes through systematic debugging.

Traceability: FR1.1, FR1.2, FR1.3, FR1.4 (rule part), FR2.2, FR3.2, FR6.4, FR9.4, FR11.1-FR11.5; NFR1.1-NFR1.10, NFR2.1-NFR2.2, NFR7.1-NFR7.14 (`nfr-requirements/security-requirements.md`, `tech-stack-decisions.md`).

Two points from the NFR review are settled here: the lock is compiled with `--universal --python-version 3.11` so the same hashed file installs on Windows, the Linux image and CI (review: Windows-compiled lock on Linux); and CI measures changed-line coverage against the push's `before` commit, not only `HEAD~1`, so every commit of a multi-commit push is inside the 80% floor (review: `HEAD~1` baseline). `pip-audit` audits both `requirements.txt` and `requirements-dev.txt`.

## Steps

### Step 1: Brownfield baseline (no code change)
- [x] Start only the database: `docker compose -f support-agent/docker-compose.yml up -d --wait db`.
- [x] Run the existing backend suite and record totals in `code-summary.md`: `cd support-agent/backend && ../.venv/Scripts/python -m pytest -q`.
- [x] Run `npm run typecheck` and `npm run build` in `support-agent/frontend/` and record the result.
- [x] Record today's Ruff, ESLint and Prettier finding counts once the tools are installed in Step 2 and Step 9 (for the clean-up record only).

### Step 2: Test runner ready and dev dependencies
- [x] New `backend/requirements-dev.in`: `-r requirements.in`, `pytest`, `pytest-cov`, `ruff`, `diff-cover`, `pip-audit`.
- [x] Install them into `support-agent/.venv` (`pip install -r backend/requirements-dev.in` for now; Step 3 replaces this with the hashed lock).
- [x] Confirm the unit-scoped command in `unit-test-instructions.md` runs (collects 0 of the new tests before Step 3).

### Step 3: Hashed Python lock files (FR11.4; NFR7.1, NFR7.3, NFR7.9)
- [x] **Red:** `backend/tests/test_lockfiles.py`:
  - every requirement line in `requirements.txt` and `requirements-dev.txt` carries `--hash=sha256:`;
  - `requirements.in` declares `httpx`;
  - an import scan of `app/`, `agent/`, `mcp_server/`, `rag/`, `db/` finds no third-party top-level module missing from `requirements.in` (standard library and local packages excluded; a small explicit name map such as `psycopg_pool` → `psycopg`, `dotenv` → `python-dotenv`);
  - a fixture lock with one unhashed line fails the hash check and names the line.
  Run it and record the failure.
- [x] **Green:** move the direct dependencies from `requirements.txt` into a new `requirements.in` (adding `httpx`), then generate the locks: `uv pip compile --universal --python-version 3.11 --generate-hashes backend/requirements.in -o backend/requirements.txt` and the same for `requirements-dev.in` → `requirements-dev.txt`. `infra/backend.Dockerfile` installs with `pip install --no-cache-dir --require-hashes -r requirements.txt`.
- [x] **Refactor:** the lock checks live in `scripts/checks/lockfiles.py` so `check.sh` and the test share them.

### Step 4: Architecture check (FR1.1, FR1.4 rule part; NFR2.2)
- [x] **Red:** `backend/tests/test_check_architecture.py` against fixture trees in `tmp_path`:
  - the current tree passes;
  - a frontend file importing a `backend/` path fails and names the file;
  - a backend module importing from `frontend/` fails;
  - a new backend route returning `HTMLResponse` (or a `text/html` response) fails and names the route; the built-bundle `StaticFiles` mount is allowed;
  - a component outside `src/api/` and `src/hooks/` calling `fetch(` fails and names the file; a test file is not flagged.
- [x] **Green:** `scripts/checks/architecture.py` (standard library: `ast` for Python, regex over `import`/`from` and `fetch(` for TypeScript), exit 1 with one line per violation.
- [x] **Refactor:** shared file walking and exclusion handling in `scripts/checks/common.py`.

### Step 5: File-size check (FR1.2; NFR2.1, NFR2.2)
- [x] **Red:** `backend/tests/test_check_file_size.py`:
  - the current tree passes (largest today: `seed.py` 330 lines, `DatabaseModal.tsx` 125);
  - a 351-line Python module fails with file and count;
  - a 201-line component under `src/components/` or `src/pages/` fails; a 201-line hook passes (350 limit);
  - a file on the exclusion list passes; a missing exclusion list fails loudly.
- [x] **Green:** `scripts/checks/file_size.py`; exclusions in the tracked `scripts/checks/size-exclusions.txt` (lockfiles, `dist/`, `node_modules/`, `.venv/`, test fixtures, `.agents/skills/` at both levels).

### Step 6: CLAUDE.md limit and `.claudeignore` (FR6.4)
- [x] **Red:** `backend/tests/test_check_claude_context.py`:
  - every `CLAUDE.md` in the repo is at most 150 lines (today `support-agent/CLAUDE.md` is 34);
  - a 151-line fixture fails and names the file;
  - `.claudeignore` at the repo root matches `.venv/`, `node_modules/`, `dist/`, `*.db`, `__pycache__/`, `.pytest_cache/`, `coverage/` and `.agents/skills/`; a missing entry fails and names it.
- [x] **Green:** `scripts/checks/claude_context.py`; new `.claudeignore` at the repo root.

### Step 7: Docs-path check (FR9.4)
- [x] **Red:** `backend/tests/test_check_docs_paths.py`:
  - a doc naming `ui/app.py` fails and names the doc and the path;
  - backticked repo paths and relative Markdown links that exist pass; URLs, code-block contents and `<placeholders>` are ignored;
  - paths are resolved from the doc's folder and from `support-agent/`.
- [x] **Green:** `scripts/checks/docs_paths.py` over `*.md` in `support-agent/` and the repo root (excluding `aidlc/`, `.agents/`, `.claude/`, `node_modules/`).
- [x] **Refactor:** run it on the current tree. Broken paths in current docs are fixed in place when the right path is clear. The three stale guides u7 removes (`SETUP.md`, `RAG_SETUP.md`, `AGENT_SETUP.md`) are listed in the tracked `scripts/checks/docs-report-only.txt`: their broken paths are printed but do not fail the check until u7 deletes them and empties that list (see Assumptions).

### Step 8: `check.sh`, `task.sh` and the git hooks (FR3.2, FR11.1; NFR1.1, NFR1.2, NFR1.3, NFR7.11, NFR7.12)
- [x] **Red:** `backend/tests/test_task_runner.py` (runs `bash`; skipped with a reason if `bash` is absent):
  - `task.sh` with no or an unknown target lists `setup dev test check reset kb-sync` and exits non-zero;
  - `task.sh kb-sync` prints "not available yet (u3)" and exits non-zero;
  - `check.sh --fast --list` and `--full --list` print their steps in order (fast: lockfiles, structure checks, ruff, ruff format, eslint, prettier, typecheck, vitest; full adds database up, backend tests with coverage, frontend build, vitest coverage, diff-coverage);
  - `check.sh` with `DIFF_COVERAGE_MIN` missing from `gates.conf` exits non-zero and says so.
- [x] **Red:** `backend/tests/test_git_hooks.py` builds a temporary git repo with a copy of `.githooks/` and a stub `support-agent/scripts/check.sh` that logs its arguments and exits with a chosen code:
  - a commit on `main` runs the check with `--full`; a commit on another branch runs `--fast`;
  - a failing stub refuses the commit and the hook output names the failing step;
  - `pre-push` runs `--full` and a failing stub refuses the push (to a local bare repo).
- [x] **Green:**
  - `scripts/checks/gates.conf` (tracked): `DIFF_COVERAGE_MIN=80`.
  - `scripts/check.sh`: resolves its own folder; finds Python (`.venv/Scripts/python`, `.venv/bin/python`, else `python3`); runs each step through `run_step <name> <command>`, stopping at the first failure with `check failed at step: <name>`; `--full` runs `docker compose up -d --wait db` first and fails naming that step if Docker is not running; backend tests use `DATABASE_URL_TEST` (`shop_test`, NFR7.7).
  - `scripts/task.sh`: `setup` (`git config core.hooksPath .githooks`, `npm ci`, dev install from `requirements-dev.txt`), `dev` (backend `uvicorn --reload` and `npm run dev`), `test` (backend pytest + vitest), `check` (`check.sh --full`), `reset` (calls the existing reset scripts from `backend/`), `kb-sync` (placeholder).
  - `.githooks/pre-commit` and `.githooks/pre-push` (POSIX sh, run in Git Bash on Windows).
- [x] **Refactor:** keep each script under 150 lines; shared helpers in `scripts/lib.sh`.

### Step 9: Frontend tooling and real typecheck (FR1.3, FR11.5; NFR1.5, NFR1.8, NFR1.10)
- [x] **Red:** `backend/tests/test_frontend_typecheck.py`: writes a uniquely named `src/__planted_type_error__.ts` with a type error, runs `npm run typecheck`, asserts a non-zero exit, and always deletes the file (skipped with a reason when `node_modules` is absent). Run it: today it passes typecheck, so the test fails.
- [x] **Green:** `package.json` `typecheck` = `tsc -p tsconfig.app.json --noEmit`; keep `src/vite-env.d.ts`.
- [x] Add dev dependencies with `npm install -D vitest @vitest/coverage-v8 jsdom @testing-library/react @testing-library/jest-dom @testing-library/user-event eslint @eslint/js typescript-eslint eslint-plugin-react-hooks globals prettier`; `package-lock.json` updated and committed.
- [x] New `vitest.config.ts` (jsdom, `src/test/setup.ts` with jest-dom, coverage provider v8 with `cobertura` and `text` reporters into `frontend/coverage/`); scripts `test` (`vitest run`), `test:coverage`, `lint` (`eslint .`), `format:check` (`prettier --check .`).
- [x] **Red:** `src/api/client.test.ts` (stubbed `fetch`): the happy path calls the right URL and returns parsed JSON; a non-OK response throws an error naming the status; a network failure is surfaced, not swallowed. Run it and record the failure (no runner yet, then the first real failing assertion).
- [x] **Green:** only test setup; no change to `client.ts` behaviour unless a test exposes a real bug (then systematic debugging, and the fix is named in `code-summary.md`).
- [x] **Red/Green:** `src/test/setup.test.tsx`: React Testing Library renders a component and jest-dom matchers work; plus two edge cases (unmounted cleanup, `userEvent` typing), proving FR11.5.
- [x] `infra/frontend.Dockerfile`: `npm ci` instead of `npm install` (NFR7.2).

### Step 10: Lint and format made blocking (FR11.2; NFR1.7, NFR1.8, NFR1.9)
- [x] `backend/pyproject.toml`: `[tool.ruff]` (target py311, line length 100, rules `E,F,W,I,B,UP`, excludes `.venv`, `.agents`) and `[tool.coverage]` settings.
- [x] `frontend/eslint.config.js` (flat config: `@eslint/js` recommended, `typescript-eslint` recommended, `react-hooks`; ignores `dist/`, `coverage/`) and `.prettierrc.json` + `.prettierignore`.
- [x] Apply the safe automatic fixes (`ruff check --fix`, `ruff format`, `eslint --fix`, `prettier --write`), then fix the remaining findings by hand without changing behaviour. After each tool's pass, run the backend suite and `npm run build` + `npm test`; both stay green.
- [x] `check.sh` runs all four as blocking steps.

### Step 11: Changed-line coverage (FR11.3; NFR1.1, NFR1.4, NFR1.6)
- [x] **Red:** `backend/tests/test_diff_coverage.py`: runs the diff-coverage step of `check.sh` (`--only diff-coverage`) in a temporary git repo with a fixture Cobertura report: a change whose new lines are 90% covered passes; 60% fails and prints the figure and threshold; a missing report fails rather than passing silently.
- [x] **Green:** `check.sh --full` runs `pytest --cov ... --cov-report=xml:coverage.xml` and `vitest run --coverage`, then `diff-cover backend/coverage.xml frontend/coverage/cobertura-coverage.xml --compare-branch=<base> --fail-under=$DIFF_COVERAGE_MIN`. The base is the merge base with `main` on a branch, `HEAD~1` on `main`, and `COVERAGE_BASE` when set (CI sets it to the push's `before` commit).

### Step 12: CI at the repo root (FR2.2, FR11.1; NFR7.4, NFR7.5, NFR7.6, NFR7.13, NFR7.14)
- [x] **Red:** `backend/tests/test_ci_workflow.py` (text checks; no YAML dependency): `.github/workflows/ci.yml` exists at the repo root and `support-agent/.github/workflows/ci.yml` does not; it triggers on push to `main`, has `permissions:` with `contents: read`, never `pull_request_target`; uses only `actions/checkout`, `actions/setup-python`, `actions/setup-node`; installs with `--require-hashes` and `npm ci`; runs `scripts/check.sh --full` with `working-directory: support-agent` and `COVERAGE_BASE` from the push's `before` commit; has `pip-audit` steps for both lock files and `npm audit --omit=dev`, each with `continue-on-error: true`; the skeleton step runs only when the LLM key secret is set and otherwise prints a skip notice; no literal key anywhere.
- [x] **Green:** write the root workflow (one job with a `pgvector/pgvector:pg16` service; `fetch-depth: 0` so the coverage base exists); delete `support-agent/.github/workflows/ci.yml`.

### Step 13: Documentation and traceability
- [x] `README.md` (support-agent): a short "Checks and tasks" section naming `bash scripts/task.sh setup|dev|test|check|reset|kb-sync`, what the hooks run, and that `setup` must be run once per clone (FR3.2 asks for the README; u7 rewrites the README later).
- [x] `docs/ai-dlc/work-plan.md`: mark #1-#5, #11 (part), #15 (part), #25 (part) in progress with the u2 tests named.
- [x] Write `code-summary.md`, `source-manifest.json` and `traceability.json` for this stage.

### Step 15: Split the four files formatting pushed past 350 lines (FR1.2, NFR2; runs before Step 14)
Requested by you after the build: `ruff format` grew `app/api/admin.py` (401), `db/seed.py` (392), `tests/test_agent.py` (373) and `tests/test_multi_agent.py` (511) past the 350-line limit. Split them with no behaviour change; the limit and the format check stay as they are.
- [x] `app/api/admin.py`: split into focused route modules under `app/api/` (for example reset, gateway controls, demo scenarios), each under 200 lines; every route keeps its path, method, request and response; `main.py` stays pure wiring (include the new routers). `test_api_structure.py` and the full suite stay green, and the architecture check passes.
- [x] `db/seed.py`: move the static seed data into `db/seed_data.py` and keep the seeding logic in `seed.py`; same rows, same order, same deterministic Faker seed. `test_init_db.py` and the seed-dependent tests stay green.
- [x] `tests/test_agent.py` and `tests/test_multi_agent.py`: split by topic into more test files (shared fixtures moved to `conftest.py` or a helper module); same test count and names, every test still collected and passing.
- [x] Run `ruff format --check`, the file-size check and the full backend suite: all green, and update `source-manifest.json` with the new and changed paths.

### Step 16: Fix found at the unit check (you chose "Fix and re-check")
The end-to-end check failed: `test_ci_workflow.py` and `test_git_hooks.py` raised `IndexError` at import inside the backend image (`Path(__file__).parents[3]` does not exist under `/app/tests`), before their skip guard ran. The review also found that `.sh` and hook files can get CRLF on a Windows checkout (Major).
- [x] **Red:** `tests/test_repo_paths.py` (checkout layout, image layout, Windows drive root, level 0) failed with `ModuleNotFoundError: repo_paths`; `tests/test_line_endings.py` (every script and hook has `eol=lf`, a new `.sh` too, Python files untouched, no `` in the working copy) failed 7 times with no rule.
- [x] **Green:** `tests/repo_paths.py` `ancestor()` returns None when the path is not deep enough; both tests use it so the checkout guard skips in the image; root `.gitattributes` sets `*.sh` and `.githooks/*` to `eol=lf`.
- [x] Full backend suite: 238 passed; Ruff check and format clean.
- [x] `bash support-agent/scripts/verify.sh` passes at the unit check (exit 0, skeleton check passed).

### Step 14: Unit run and full check
- [x] Run the unit-scoped command (all new test files) green.
- [x] Run `bash support-agent/scripts/task.sh setup`, then `bash support-agent/scripts/check.sh --full` green, and record its output summary (including the diff-coverage figure) in `code-summary.md`.

## Assumptions

- The docs-path check reports, rather than fails, on the three stale guides (`SETUP.md`, `RAG_SETUP.md`, `AGENT_SETUP.md`) through the tracked `docs-report-only.txt` (Step 7), because FR9.1 gives their removal to u7; every other doc is checked blocking from this unit on. u7 empties the list when it deletes them.
- The lint clean-up (Step 10) touches many files with formatting-only and safe-fix edits; no behaviour change is intended, and the existing suites staying green is the evidence.
- GitHub Actions are pinned to major-version tags (NFR7.6, as recorded in NFR Requirements); pinning to commit SHAs was raised as a minor review point and is left for you to ask for.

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
