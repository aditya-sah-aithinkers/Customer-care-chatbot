# Code Summary: u2-quality-gates

Status: built. Step 15 split the four files that formatting had pushed past the size limit. `check.sh --full` passes every step, including `structure`, when the coverage base is set; see "Results". Steps 10, 14 and 15 are ticked.

## Brownfield baseline (Step 1, before any change)

- Backend `pytest -q` (Postgres `shop_test` up): 147 passed, 0 failed, 1 warning (psycopg_pool DeprecationWarning).
- Frontend `npm run typecheck` exit 0. At that point it was `tsc --noEmit` on the root tsconfig, which checks nothing. `npm run build` passed (bundle 167.97 kB).
- Lint baseline, with the planned config: Ruff found 160 issues (134 E501, 16 I001, 3 UP017, 2 E731, 2 B905, 1 W292, 1 B904, 1 UP041), and `ruff format` would have reformatted 69 files. ESLint found 1 error (`react-hooks/set-state-in-effect` in `DatabaseModal.tsx`). Prettier flagged 10 files.

## Files

New:
- `.claudeignore`
- `.githooks/pre-commit`, `.githooks/pre-push`
- `.github/workflows/ci.yml`
- `support-agent/scripts/check.sh`, `task.sh`, `lib.sh`
- `support-agent/scripts/checks/`: `check_common.py`, `lockfiles.py`, `architecture.py`, `file_size.py`, `claude_context.py`, `docs_paths.py`, `gates.conf`, `size-exclusions.txt`, `docs-report-only.txt`
- `support-agent/backend/requirements.in`, `requirements-dev.in`, `requirements-dev.txt`
- Backend tests: `test_lockfiles.py`, `test_check_architecture.py`, `test_check_file_size.py`, `test_check_claude_context.py`, `test_check_docs_paths.py`, `test_task_runner.py`, `test_git_hooks.py`, `test_frontend_typecheck.py`, `test_diff_coverage.py`, `test_ci_workflow.py`
- `support-agent/frontend/vitest.config.ts`, `eslint.config.js`, `.prettierrc.json`, `.prettierignore`, `src/test/setup.ts`, `src/test/setup.test.tsx`, `src/api/client.test.ts`

Modified:
- `support-agent/backend/requirements.txt` (regenerated as a hashed universal lock), `pyproject.toml`
- `infra/backend.Dockerfile` (`--require-hashes`), `infra/frontend.Dockerfile` (`npm ci` plus the lock file)
- `frontend/package.json` and `package-lock.json`
- Docs: `README.md`, `CLAUDE.md`, `AGENTS.md`, `docs/ai-dlc/architecture.md`, `docs/ai-dlc/work-plan.md`
- Lint-only edits:
  - Ruff fix plus format across about 70 files in `backend/` (app, agent, mcp_server, rag, db, tests)
  - Hand fixes in `agent/chat.py` (docstring), `check_llm.py`, `checker.py`, `llm.py`, `mcp_tools.py` (comment), `policy_agent.py`, `app/api/admin.py`, `app/api/db_viewer.py`, `app/services/session_store.py`, `db/init_db.py`, `db/seed.py`, `mcp_server/common.py`, `embedder.py`, `retriever.py`, `rag/eval_retrieval.py`, `rag/ingest.py`, `tests/test_rag.py`, `tests/test_multi_agent.py`
  - Prettier on `index.html`, `tsconfig.json`, `src/index.css`, `ChatPane.tsx`, `KnowledgeTab.tsx`, `TimelineTab.tsx`, `TopBar.tsx`, `DatabaseModal.tsx`, `useChatStream.ts`, `SupportChatPage.tsx`

Deleted:
- `support-agent/.github/workflows/ci.yml`

## Key decisions

- **Extra direct dependency.** `requirements.in` also declares `pydantic`. `app/schemas.py` imports it directly, and the import-scan test that the plan requires would fail without it. The installed set does not change, because fastapi already depends on it. `pytest` stays a runtime dependency because `verify.sh` runs pytest inside the backend image.
- **Behaviour-neutral hand fixes.** Long string literals were split with implicit concatenation, so their values are byte-identical. The SQL in triple-quoted strings got extra whitespace or newlines only. `zip(..., strict=False)` keeps the old behaviour. One lambda became a `def` (twice). `raise ... from err` was added in `parse_amount`.
- **One ESLint suppression.** `DatabaseModal.tsx` has an inline `eslint-disable-next-line react-hooks/set-state-in-effect` with a reason. `refresh()` sets state only after an await, so the rule's finding is a false positive.
- **Docs-path rules.** References resolve from the doc's folder, from `support-agent/` and from the repo root. The root was added so that `../.githooks/` and `aidlc/...` resolve. Bare generated-folder names such as `node_modules/` are ignored. Broken paths in current docs were fixed in place in AGENTS.md, CLAUDE.md, README.md, architecture.md and work-plan.md.
- **Lint scope.** Ruff runs over `backend/` and `../scripts`, using `--config backend/pyproject.toml`.
- **Python override.** `check.sh` and `task.sh` accept a `PYTHON` override, the same way `verify.sh` does. The diff-coverage test uses it.

## Step 15: file split

The four files that `ruff format` pushed past 350 lines were split with no behaviour change. The 350/200 limits, the size-exclusion list, the format check and the 80% threshold were not changed.

| File | Before | After | Where the rest went |
|---|---|---|---|
| `backend/app/api/admin.py` | 401 | 67 | `run_command` and `POST /api/reset` stay. New `app/api/admin_demos.py` (112): `POST /api/race` and `POST /api/gateway-demo`, copied unchanged. New `app/api/scenarios.py` (106): `POST /api/scenarios/run`. New `app/services/scenario_cases.py` (163): its single-call cases as data. |
| `backend/db/seed.py` | 392 | 284 | New `db/seed_data.py` (191): `PRODUCTS`, `CARRIERS`, `PAY_METHODS`, the edge-case customers and orders (`EDGE_CUSTOMERS`, `EDGE_ORDERS`), and the printed summary. `Seeder.seed_edge_cases` now loops over that table. |
| `backend/tests/test_agent.py` | 373 | 196 | 7 LLM-wrapper unit tests stay. New `tests/test_agent_mcp.py` (195): the 4 tests that use real MCP servers. |
| `backend/tests/test_multi_agent.py` | 511 | 196 | 7 helper, triage and code-check tests stay. New `tests/test_orchestrator.py` (310): the 9 orchestrator tests and `FakeTools`. |

Changed with it:
- `backend/app/main.py`: still pure wiring. It now also includes `admin_demos.router` and `scenarios.router`. All three routers keep `prefix="/api"` and `tags=["admin"]`.
- `backend/tests/scripted.py`: now holds the shared helpers `triage_json`, `APPROVE`, `STRICT` and `step`, which used to be in `test_multi_agent.py`.
- `backend/tests/test_fast_paths.py`: imports those helpers from `scripted` instead of from `test_multi_agent`. That is a one-line change and the test bodies are unchanged.
- `docs/ai-dlc/architecture.md`: the module list names the new `api/` and `services/` modules.

How "no behaviour change" was shown:
- **OpenAPI.** The sha256 of `app.openapi()` with sorted keys is the same before and after: `c41ea947...0ab2c`. Every path, method, request and response schema is unchanged.
- **Route handlers.** The ASTs of `run_command`, `reset`, `race`, `gateway_demo` and `_result_pass` match HEAD. `run_scenarios` was restructured, so it was tested with a stub `call_mcp_tool` in two result variants, one of which makes predicates raise. The HEAD handler and the new one made the same 17 MCP calls in the same order with the same arguments (idempotency keys normalised), and their JSON responses were byte-identical.
- **Seed.** HEAD `seed.py` and the split `seed.py` each seeded `shop_test`. The results were identical in:
  - the printed output;
  - the rows of every table (products 22, customers 206, orders 514, order_items 1053, payments 514, shipments 402, refunds 20);
  - every timestamp and ETA relative to `NOW`.
  The only value left out is the E1010 `paid_at`, which comes from the database default `now()`, so it differs on every run.
- **Tests.**
  - The four files together still hold the same 27 tests (11 + 16), and every test name is unchanged.
  - The AST of each test function and helper matches HEAD. The one exception is `test_triage_validates_what_the_model_says`, which differs only by Step 10's existing lambda-to-def lint fix.
  - All 220 tests in the suite are collected and pass.

## Bugs found with systematic debugging (failing test first)

1. **Module shadowing.** `scripts/checks/common.py` replaced `mcp_server/common.py` on `sys.path`, so `test_policy`, `test_rag` and `test_tools` failed to collect in the full run.
   - Regression test: `test_lockfiles.py::test_check_modules_never_shadow_backend_modules`.
   - Fix: renamed the module to `check_common.py`.
2. **Backend lines missing from the diff-coverage gate.** With `relative_files = true`, the backend `coverage.xml` had sources relative to `backend/`. diff-cover runs from `support-agent/`, so it found "No lines with coverage information" and passed without measuring anything.
   - Regression test: `test_diff_coverage.py::test_real_backend_report_is_mapped_to_the_changed_files`.
   - Fix: `relative_files = false` (absolute sources).
3. **Frontend tests leaking into each other.** RTL did not clean up between tests because Vitest globals are off. This was caught Red by `setup.test.tsx` ("unmounts the previous test's tree").
   - Fix: `afterEach(cleanup)` in `src/test/setup.ts`.

## Red evidence (excerpts)

| Step | Red result |
|---|---|
| Step 3 | 4 failed: `requirements.txt` lines without `--hash`, and `FileNotFoundError` for `requirements-dev.txt` and `requirements.in` |
| Steps 4-7 | `ModuleNotFoundError: No module named 'architecture'`, then `'file_size'`, `'claude_context'`, `'docs_paths'`. After that, `test_current_*` failed on `.claudeignore: missing` and on the missing report-only list. |
| Step 8 | 9 failed and 4 errors (no `task.sh`, `check.sh` or `.githooks/`) |
| Step 9 typecheck | `assert 0 != 0`: the planted type error passed `tsc --noEmit` |
| Step 9 `client.test.ts` | `npm test` gave "Missing script: test" (no runner). With the runner, the 7 tests passed first time. They describe existing behaviour, and no bug was found. |
| Step 9 `setup.test.tsx` | 2 failed (no cleanup) |
| Step 11 | 4 failed: "diff-coverage: not built yet" |
| Step 12 | 1 failed and 7 errors (no root workflow) |

## Results (final runs, after Step 15)

- **Unit-scoped backend command** (10 files): 73 passed, 0 failed.
- **Unit-scoped frontend command**: 12 passed.
- **Check-module coverage** (`--cov=../scripts/checks`): 97% (TOTAL 311 statements, 10 missed).
- **Full backend suite** (`pytest -q`, Postgres `shop_test`): 220 passed, 0 failed, 1 warning (psycopg_pool DeprecationWarning).
  - The split files hold 7 + 4 + 7 + 9 = 27 tests, the same as before (11 + 16).
- **`ruff check`, `ruff format --check`** (92 files) **and the `structure` step**: all pass.
  - The `structure` step covers the architecture, file-size, CLAUDE.md and docs-path checks.
  - The docs-path check still reports, without failing, on the stale guides that u7 will delete.
- **`bash support-agent/scripts/task.sh setup`**: exit 0.
- **`bash support-agent/scripts/check.sh --full`**, default base: every step through `vitest-coverage` passes. These include lockfiles, structure, ruff, ruff-format, eslint, prettier, typecheck, vitest, database, backend-tests, frontend-build and vitest-coverage. `diff-coverage` then fails with "coverage base 'HEAD~1' is not a commit", because this repo has only one commit and no parent on `main`. This is not a code gap.
- **`COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full`**: "check (full): all steps passed", exit 0.
  - Diff coverage: **85%** (325 changed lines, 46 missing), so the 80% gate passes.
  - `COVERAGE_BASE` is the override the check is designed to take (Step 11), and CI sets it to the push's `before` commit.
- **Diff coverage once the new files are included.** Untracked files are not in a git diff, so diff-cover does not see them. This affects the u1 and u2 new files and the Step 15 modules.
  - From the same coverage reports, the untracked source files have 589 executable lines with 70 missed.
  - Combined with the tracked diff, that is an estimated **87.3%**, still above 80%.
  - The new route modules are only partly covered: `admin_demos.py` 12/26, `scenarios.py` 14/38, `scenario_cases.py` 15/21. They had no tests before the split either (the old `admin.py` was at 31%).
- **Frontend** typecheck, build, Vitest, ESLint and Prettier all pass.

## Tests not run, and why

- CI (`.github/workflows/ci.yml`) has not been run, because nothing has been pushed.
- The CI skeleton step (`verify.sh` with the `GEMINI_API_KEY` secret) has not been run.

## Deviations

- **Step 2 install.** I ran `pip install pytest pytest-cov ruff diff-cover pip-audit` instead of `pip install -r backend/requirements-dev.in`, because `requirements.in` did not exist until Step 3.
- **CI has no `pgvector` service container.** `check.sh --full` starts the same `pgvector/pgvector:pg16` itself with `docker compose up -d --wait db`. A service on host port 5432 would collide with it.
- **Coverage scope.** The backend coverage step also measures `../scripts`.
- **Step 15 `seed.py` split.**
  - The plan named only "static seed data". The fixed edge-case orders (E1001-E1014) also moved into `seed_data.py` as a data table (`EDGE_CUSTOMERS`, `EDGE_ORDERS`). Moving only the catalogue left `seed.py` at 357 lines.
  - `seed.py` finds `seed_data.py` by appending its own folder to `sys.path`. That way it still works when run as a script, when imported by `init_db.py` and when loaded from a file path by `conftest.py`.
- **Step 15 `admin.py` split.**
  - The scenario cases moved to `app/services/scenario_cases.py`, not under `app/api/`, so that `app/api/` holds only routers.
  - `run_scenarios` now loops over the cases, and the two-call scenarios are separate helpers. It was proven equivalent by a stubbed side-by-side run against HEAD.
- **Step 15 test helpers.** The shared helpers moved into `tests/scripted.py`, and `test_fast_paths.py` (outside the four files) now imports them from there.
- **Step 15 docs.** `docs/ai-dlc/architecture.md` now names the new modules.
- **Step 14 coverage base.** `check.sh --full` was recorded green with `COVERAGE_BASE=HEAD`. With the default base, the single-commit repo has no `HEAD~1`. No gate, limit or threshold was changed.

## Step 16: fix found at the unit check

- Cause: in the backend image the tests sit at `/app/tests`, so `Path(__file__).resolve().parents[3]` raised `IndexError` at import in `test_ci_workflow.py` and `test_git_hooks.py`, before their skip guard.
- New: `.gitattributes` (`*.sh`, `.githooks/*` `eol=lf`, from review Major), `backend/tests/repo_paths.py`, `backend/tests/test_repo_paths.py` (4 tests), `backend/tests/test_line_endings.py` (14 tests).
- Changed: `backend/tests/test_ci_workflow.py`, `backend/tests/test_git_hooks.py` (root found with `ancestor()`).
- Red: `ModuleNotFoundError: No module named 'repo_paths'`; then 7 failed line-ending tests with no rule. Green: all 18 pass.
- Full backend suite: 238 passed, 0 failed.
