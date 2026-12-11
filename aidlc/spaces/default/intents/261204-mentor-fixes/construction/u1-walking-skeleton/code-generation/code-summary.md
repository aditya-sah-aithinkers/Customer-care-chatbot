# Code Summary: u1-walking-skeleton

Built from `code-generation-plan.md` (approved) with TDD (Red → Green → Refactor) for every behaviour change and systematic debugging for the backend-root bug. All paths are under `support-agent/`. Not changed: the Triage → Policy → Checker flow, every MCP tool's inputs and outputs, every chat/SSE/admin payload. Only `/health/ready` changed, contract first (`docs/api-contract.md`, then `backend/app/schemas.py`, then `backend/app/api/health.py`).

## Step 1: brownfield baseline (before any edit)

| Check | Result |
|---|---|
| `docker compose up -d db` | db container started, healthy |
| `cd backend && ../.venv/Scripts/python -m pytest -q` | **94 passed**, 1 warning (psycopg_pool `open` deprecation) |
| `cd frontend && npm install && npm run typecheck` | exit 0, but `tsc --noEmit` on the root `tsconfig.json` checks nothing (TD5, owned by U2) |
| `cd frontend && npm run build` | **fails**: `src/api/client.ts(9,31): error TS2339: Property 'env' does not exist on type 'ImportMeta'` and `vite.config.ts(4,19): error TS2580: Cannot find name 'process'` (no `vite-env.d.ts`, no `@types/node`; U2 FR1.3) |

`npm install` created `frontend/node_modules/` and `frontend/package-lock.json` (there was no lock file before).

## Step 2: test runner

Unit-scoped command from `unit-test-instructions.md` ran before any new test existed: `ERROR: file or directory not found: tests/test_config_paths.py` (0 new tests). `pytest-cov 7.1.0` installed into `support-agent/.venv` only.

## Files changed

| File | Change |
|---|---|
| `backend/app/config.py` | `BACKEND_ROOT = parents[1]` (was `parents[2]`, i.e. `support-agent/`, `/` in the image); new `frontend_dist_dir()`; new `configure_logging()` (INFO key-value lines of the `app` logger tree to stderr, once) |
| `backend/app/main.py` | removed the redundant `sys.path` insert; static mount via `frontend_dist_dir()`; calls `configure_logging()`. Still pure wiring |
| `backend/app/services/mcp_manager.py` | missing `servers.json` → `component=mcp event=config_missing path=...`; per-server `server_errors`; `component=mcp event=start_failed server=... error=...` replaces the stderr print; `component=mcp event=started up=... down=...`; `import os` at module level; error text unwraps exception groups, no env values |
| `backend/app/schemas.py` | new `ReadinessResponse` (`status: ready|not_ready`, `ready`, `database: up|down`, `servers`, `missing`) |
| `backend/app/api/health.py` | 200/503 `JSONResponse` with one body shape; database probe in a worker thread with a 1.5 s timeout; empty server map is not ready; `component=health event=not_ready` logged on change only; connection errors never reach the body (70 lines) |
| `backend/mcp_server/embedder.py` | `FastEmbedder` passes `cache_dir=FASTEMBED_CACHE_PATH` when set |
| `backend/db/init_db.py` (new, 118 lines) | first-run-only init: expected tables parsed from `schema.sql` + migrations; seeds + migrates when any is missing; ingests when `kb_chunks` is empty; `main()` returns 0, or 1 with `component=init event=failed step=...`. Reuses `seed.seed()`, `apply_migrations.main()`, `ingest.run()` |
| `scripts/skeleton_check.py` (new) | standard-library check: `evaluate(ready, llm_info, events)`, SSE parser, 120 s chat deadline, one retry after 10 s on rate-limit/temporary errors, exit 0/1, no env values printed |
| `scripts/verify.sh` (new) | pre-flight (.env, Docker, Compose ≥ v2.20), `docker compose up -d --build --wait` with init and backend-ready durations, backend tests in the container against `shop_test`, frontend install/typecheck/build, skeleton check; stops at the first failing step and names it; runs from any folder |
| `docker-compose.yml` | new `init` service (backend image, `python db/init_db.py`, after `db` healthy, `FASTEMBED_CACHE_PATH=/models`); backend gets the `models` volume, `depends_on init: service_completed_successfully` and a `/health/ready` healthcheck (start 180 s, every 10 s, timeout 5 s, 3 retries); frontend waits for `backend: service_healthy`; new `models` volume |
| `infra/backend.Dockerfile` | `HEALTHCHECK` on `/health/ready`, `--start-period=180s --interval=10s` |
| `docs/api-contract.md` | `/health/ready` 200/503 contract |
| `docs/deployment.md`, `README.md` | readiness meaning (no `degraded`), init service, first-run timing, `models` volume, `docker compose down -v`, `bash scripts/verify.sh` |
| `docs/ai-dlc/work-plan.md` | issues #6 (part) and #22 (part) in progress with the u1 tests named |

## Tests added (all in `backend/tests/`)

| File | Tests |
|---|---|
| `test_config_paths.py` (8) | `test_backend_root_holds_servers_json_and_app_package`, `test_every_configured_mcp_script_exists_under_backend_root`, `test_project_root_is_backend_parent`, `test_env_prefers_backend_file`, `test_env_falls_back_to_project_file`, `test_env_without_any_file_uses_process_environment`, `test_static_dir_is_project_frontend_dist_when_built`, `test_static_dir_is_skipped_when_not_built` |
| `test_mcp_startup.py` (5) | `test_missing_config_is_logged_with_path_and_no_server_is_up`, `test_crashing_server_is_down_with_error_and_others_stay_up`, `test_started_log_lists_up_and_down_servers`, `test_app_info_lines_reach_stderr_once_without_third_party_noise`, `test_environment_secret_never_reaches_log_or_status` |
| `test_health_ready.py` (7) | `test_all_up_is_200_ready`, `test_one_server_down_is_503_naming_it`, `test_database_error_is_503_with_same_body_shape`, `test_slow_database_answers_503_within_two_seconds`, `test_manager_never_started_is_503_with_empty_servers`, `test_body_never_contains_connection_string`, `test_not_ready_is_logged_on_change_only` |
| `test_api_structure.py` (+2) | `test_readiness_contract_documents_200_and_503_with_one_body`, `test_readiness_schema_has_no_degraded_status` |
| `test_embedder_cache.py` (4) | `test_cache_path_setting_is_passed_as_cache_dir`, `test_without_cache_path_no_cache_dir_is_passed`, `test_empty_cache_path_counts_as_unset`, `test_hash_provider_never_touches_fastembed` |
| `test_init_db.py` (7) | `test_expected_tables_come_from_schema_and_migrations`, `test_expected_tables_follow_a_new_migration`, `test_empty_database_gets_full_init`, `test_second_run_changes_nothing_and_skips`, `test_interrupted_init_missing_a_table_gets_full_reinit`, `test_empty_knowledge_base_gets_ingest_only`, `test_unreachable_database_exits_non_zero_naming_the_step` |
| `test_skeleton_check.py` (20) | 14 for `evaluate` and helpers (incl. `test_unicode_hyphen_thirty_day_wording_passes`), 6 for the runner (incl. `test_main_passes_on_a_console_that_cannot_encode_the_reply`); originally 13 for `evaluate` / `parse_sse` / `is_temporary` (grounded+approved+final passes; "30-day window" passes; FAQ-only not grounded; not approved; checker off; stopped not final; no 30 days; error event; not ready names missing servers; every failure listed; LLM not configured; SSE parsing; temporary-error detection) and 5 for the runner against a local stdlib HTTP stub (`test_main_passes_against_a_healthy_stack`, `test_main_fails_without_chatting_when_not_ready`, `test_main_retries_once_after_a_temporary_provider_error`, `test_main_reports_a_permanent_provider_error_without_retry`, `test_main_fails_clearly_when_backend_is_unreachable`) |

Total new: 53 tests (8 + 5 + 7 + 2 + 4 + 7 + 20).

## Red outputs (each test seen failing before its code)

- **Step 3 (root bug, systematic debugging).** Evidence first: `BACKEND_ROOT` printed `C:\Users\balin\Desktop\FDE_new\support-agent`, `servers.json` there: `False`. Red run: `5 failed, 3 passed` — `test_backend_root_holds_servers_json_and_app_package`, `test_every_configured_mcp_script_exists_under_backend_root`, `test_project_root_is_backend_parent` (assertion), and both static-dir tests (`AttributeError: module 'app.config' has no attribute 'frontend_dist_dir'`). The three `.env` order tests passed at once: they pin behaviour that was already correct (BR1.3, "unchanged in effect").
- **Step 4.** `4 failed`: `AttributeError: 'McpManager' object has no attribute 'server_errors'` (missing-config case, crash case, started log, secret). Logging-visibility test: `1 failed` with `ImportError: cannot import name 'configure_logging' from 'app.config'`.
- **Step 5.** `7 failed` in `test_health_ready.py`: all-up body missing `ready`/`missing`; `assert 200 == 503` for one server down, slow database and never-started manager; `'detail' not in {'detail': 'Database unavailable: connection to postgresql://support:hunter2pw@db:5432/shop refused'}` (today's 503 leaked the database URL including the password); `postgresql://` found in the body; no `event=not_ready` log line. `test_api_structure.py`: `2 failed` (`assert {'200'} >= {'200', '503'}`, `KeyError: 'ReadinessResponse'`).
- **Step 6.** `1 failed, 3 passed`: the stub received `{'model_name': 'BAAI/bge-small-en-v1.5'}` without `cache_dir`. The other three pin today's behaviour (no cache dir when unset, hash never touches fastembed).
- **Step 7.** `ModuleNotFoundError: No module named 'init_db'` (collection error).
- **Step 8.** `ModuleNotFoundError: No module named 'skeleton_check'` (collection error). The five runner tests were added after the runner existed (see Deviations) and were proven by mutation: disabling the retry failed `test_main_retries_once_after_a_temporary_provider_error`; bypassing the not-ready precondition failed `test_main_fails_without_chatting_when_not_ready`. Both mutations were reverted.

Debugging during Green: `test_slow_database_answers_503_within_two_seconds` first measured 3.0 s. Hypothesis: the endpoint answers at 1.5 s, but a `TestClient` used without `with` opens a new event loop per request and waits for the abandoned probe thread while closing it. Confirmed by timing inside one long-lived client (as under uvicorn): green, and the test still fails if the timeout is removed. `test_app_info_lines_reach_stderr_once_without_third_party_noise` failed only when run after `test_api_structure.py` (importing `app.main` had already configured logging); the test now asserts the invariant (exactly one app handler) instead of a count of newly added handlers.

## Final results (Step 12)

- Unit-scoped command (7 files): 47 passed at Step 12 (before the 7 later skeleton-check tests); `tests/test_skeleton_check.py` now 20 passed.
- Full backend suite: **140 passed** in 182 s at Step 12 (94 baseline + 46 new); final run after all changes: **147 passed** in 192 s (94 baseline + 53 new), no failures.
- Coverage of changed code (full suite, `pytest-cov`): `app/api/health.py` 97%, `app/config.py` 95%, `app/schemas.py` 100%, `db/init_db.py` 82%, `mcp_server/embedder.py` 95%, `scripts/skeleton_check.py` 97% (after the runner tests; 61% before). `app/services/mcp_manager.py` reports 68% for the whole file because `parse_result`, `call_mcp_tool` and `warm_up_ollama` are unchanged code exercised only by the running app; every changed line is covered.
- Note for Build and Test: `--cov=db.init_db` in `unit-test-instructions.md` cannot resolve (the name `db` is `mcp_server/db.py` on the test path); use `--cov=db` from `backend/` (directory) as above.

## verify.sh

`bash support-agent/scripts/verify.sh` was run twice. **Result: FAILED at step 2 both times; not passing.**

1. First run: environment failure. Docker Hub timed out (`TLS handshake timeout` resolving `python:3.11-slim` and `node:22-alpine`); no image was built.
2. Second run: the network was back; the build stopped at the **frontend image**: `npm run build` fails with the two baseline TypeScript errors (`src/api/client.ts` TS2339, `vite.config.ts` TS2580). This is the pre-existing U2/FR1.3 defect, not a U1 regression.

The same steps were then run **without the frontend service**, to prove everything U1 owns:

| verify.sh step | Command | Result |
|---|---|---|
| 2 (without frontend) | `docker compose up -d --build --wait backend` | exit 0: `init` exited 0, `backend` **healthy** (readiness healthcheck). Logs: `component=init event=seeded missing_before=chat_turns tables=18`, `component=init event=skipped_ingest chunks=40`, `component=mcp event=started up=orders,payments,shipping,tickets,knowledge down=` |
| 3 | `docker compose exec -T -e DATABASE_URL_TEST=...@db:5432/shop_test backend python -m pytest -q` | **127 passed** (the 18 skeleton-check tests skip in the image by design) |
| 4 | frontend typecheck/build | not re-run: fails as in the baseline |
| 5 | `python scripts/skeleton_check.py` | first attempt: all conditions passed, then the script crashed printing the reply (`UnicodeEncodeError` on U+2011 in a cp1252 Windows console) and exited 1. Fixed test-first (see below). Second attempt: **`skeleton check passed`**, exit 0; reply: "You can return most items within **30 days of delivery** ..." citing `returns_and_refunds.md`. |

Note on the demo database: the existing `shop` database was missing `chat_turns` (it pre-dated migration 005), so `init` treated it as not fully initialised and re-seeded the demo shop data (BR3.1, approved design). `kb_chunks` (40 rows) was left alone. Later starts will skip both.

Bug found by the real run (systematic debugging, reproduced first): the skeleton check crashed when printing a reply containing characters the Windows console cannot encode, and the BR4.4 pattern accepted only an ASCII hyphen while the model writes "30‑day" with U+2011. Red: `test_main_passes_on_a_console_that_cannot_encode_the_reply` (`UnicodeEncodeError: 'charmap' codec can't encode character '‑'`) and `test_unicode_hyphen_thirty_day_wording_passes` (`'answer does not state the return window (30 days)'`). Green: a `say()` print helper that replaces unencodable characters; the pattern also accepts U+2010, U+2011 and U+2013 as the hyphen.

## Not done, and why

- Frontend build: still fails (baseline, U2 FR1.3). U1 does not change the frontend; because `infra/frontend.Dockerfile` runs `npm run build`, `docker compose up --build` and verify.sh cannot pass end to end until that fix lands or is pulled into U1. This needs the person's decision.
- `verify.sh` as a whole has not passed (frontend image). The skeleton check itself passed against the real backend stack; issues #6 and #22 stay "in progress" in `docs/ai-dlc/work-plan.md` until verify.sh passes and the person approves the skeleton.
- The stack (`db`, `backend`) was left running; `docker compose down` stops it.
- `docs/mentor-issues-checklist.md` (issue → change → test) is created by U7 per the unit plan; the u1 rows are in `traceability.json` and above.

## Update 2026-12-04: frontend build fix pulled into U1 (person's decision)

- The person chose "Fix it in u1": the minimal FR1.3 build fix moves forward from U2. Added `frontend/src/vite-env.d.ts` (`/// <reference types="vite/client" />`) and the dev dependency `@types/node@^22` (`package.json`, `package-lock.json`). Proof it was failing: the baseline `npm run build` errors TS2339 (`import.meta.env`) and TS2580 (`process`) above; after the fix `npm run build` exits 0. U2 still makes `npm run typecheck` actually check `src/` and adds Vitest.
- `bash support-agent/scripts/verify.sh`: **all 5 steps passed**. Init 1 s and backend healthy 7 s on the already-initialised volume; backend suite passed in the container against `shop_test`; frontend typecheck and build passed; skeleton check passed with a checker-approved reply grounded in `returns_and_refunds.md` stating 30 days.
