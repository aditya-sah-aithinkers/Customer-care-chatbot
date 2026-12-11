# Code Generation Plan: u1-walking-skeleton

## Summary

- Builds: correct backend/project roots so all five MCP servers start, honest `/health/ready` (503 + defined body), first-run-only database init as a Compose service with a shared embedding-model cache, the scripted skeleton check and `verify.sh`
- Touches: `backend/app/config.py`, `backend/app/services/mcp_manager.py`, `backend/app/api/health.py`, `backend/app/schemas.py`, `backend/mcp_server/embedder.py`, new `backend/db/init_db.py`, `docker-compose.yml`, `infra/backend.Dockerfile`, new `scripts/skeleton_check.py` and `scripts/verify.sh`, `docs/api-contract.md`, `docs/deployment.md`, `README.md`
- Tests: 6 pytest files, about 36 tests (unit + database integration against `shop_test`), plus the end-to-end skeleton check run by `verify.sh`

All paths are under `support-agent/` unless they start with `aidlc/`. Not changed: the Triage → Policy → Checker flow, every MCP tool's inputs and outputs, every chat/SSE/admin payload. Every bug fix follows systematic debugging: reproduce with a failing test first. Every behaviour change follows TDD (Red → Green → Refactor) with the test-driven-development skill.

Traceability: FR5.1 (BR1.x), FR5.2 (BR2.x), FR3.1 (BR3.x), FR11.6 (BR4.x), NFR4, NFR8, NFR9 (`nfr-requirements/`).

## Steps

### Step 1: Brownfield baseline (no code change)
- [x] Start only the database: `docker compose up -d db` (from `support-agent/`).
- [x] Run the existing backend suite and record the result in `code-summary.md`: `cd support-agent/backend && ../.venv/Scripts/python -m pytest -q`.
- [x] Run the frontend `npm run typecheck` and `npm run build` and record the result.

### Step 2: Test runner ready
- [x] Confirm the unit-scoped command in `unit-test-instructions.md` runs (collects 0 new tests before Step 3).
- [x] Install `pytest-cov` into the local dev virtualenv only (`support-agent/.venv`), so Build and Test can measure coverage on changed code. It is not added to the image requirements; u2 pins dev dependencies.

### Step 3: Backend and project roots (FR5.1, BR1.1-BR1.3): bug fix
- [x] **Red:** `backend/tests/test_config_paths.py`. Asserts that `BACKEND_ROOT` is the folder holding `servers.json` and the `app` package, and that `REPO_ROOT` is its parent. Asserts `.env` lookup order (backend, then project root, then environment). Asserts the static mount path is `REPO_ROOT/frontend/dist` and is skipped when absent. Run it and record the failure (today `BACKEND_ROOT` is `support-agent/`).
- [x] **Green:** `config.py`: `BACKEND_ROOT = parents[1]`. `REPO_ROOT` stays its parent. Admin Reset and `McpManager` keep using `BACKEND_ROOT`, so both now run from the right folder.
- [x] **Refactor:** remove the now-redundant `sys.path` insert in `main.py` only if the tests and app start still pass. Otherwise leave it.

### Step 4: Visible MCP start-up failures (FR5.2, BR2.1, NFR9.5-NFR9.7)
- [x] **Red:** `backend/tests/test_mcp_startup.py`, run with a temporary `servers.json` and small fake server scripts:
  - A missing config file logs `component=mcp event=config_missing` with the path, and leaves all statuses empty or down.
  - A server whose script crashes is `down` with an error string. The other servers are still `up`.
  - The failure log line names the server.
  - An environment secret value never appears in the log.
  - A started log lists up and down names.
- [x] **Green:** `mcp_manager.py`:
  - Use the `logging` key-value lines instead of the stderr print.
  - Record per-server `error` beside `server_status` (new `server_errors` dict, same object).
  - Catch a missing `servers.json`.
- [x] **Refactor:** move the inline `import os` to module level.

### Step 5: Readiness contract first (FR5.2, BR2.2-BR2.3, NFR4.1, NFR4.3)
- [x] **Contract:** update `docs/api-contract.md` (`/health/ready`: 200/503, body `{status: ready|not_ready, ready, database, servers, missing}`). Add a `ReadinessResponse` model to `backend/app/schemas.py`.
- [x] **Red:** `backend/tests/test_health_ready.py`:
  - All up gives 200 with `ready: true`.
  - One server down gives 503 with `missing` naming it.
  - Database raising gives 503 with `database: "down"` in the same body shape, not `{detail}`.
  - A database probe slower than the timeout answers 503 within 2 s.
  - A manager that never started gives 503 with empty servers.
  - The body never contains `DATABASE_URL`.
- [x] **Red:** update `backend/tests/test_api_structure.py` where it expects `degraded`.
- [x] **Green:** `health.py`: `JSONResponse` with an explicit status code, and a database probe run in a worker thread with a 1.5 s timeout. Log `component=health event=not_ready` on a change of state only.
- [x] **Refactor:** keep `health.py` under 80 lines.

### Step 6: Embedding model cache (FR3.1, BR3.4, NFR8.13)
- [x] **Red:** `backend/tests/test_embedder_cache.py`, with fastembed's `TextEmbedding` replaced by a stub that records its arguments:
  - With `FASTEMBED_CACHE_PATH` set, the stub receives that `cache_dir`.
  - Without it, no `cache_dir` is passed, keeping today's behaviour.
  - The `hash` provider never touches fastembed.
- [x] **Green:** `embedder.py` `FastEmbedder` passes `cache_dir=os.getenv("FASTEMBED_CACHE_PATH")` when set.

### Step 7: First-run-only database init (FR3.1, BR3.1-BR3.3, NFR8.6-NFR8.8, NFR9.4, NFR9.8-NFR9.9)
- [x] **Red:** `backend/tests/test_init_db.py`, an integration test against `shop_test` with `EMBEDDING_PROVIDER=hash`:
  - The expected-table list parsed from `schema.sql` plus `migrations/*.sql` includes `customers`, `store_credits`, `kb_chunks`, `chat_turns` and `demo_meta`.
  - An empty database gets a full init: every expected table exists, customers are seeded and `kb_chunks` > 0.
  - A second run changes no row counts and logs `skipped_seed`, `skipped_ingest`.
  - A database missing `chat_turns` (an interrupted init) gets a full re-init.
  - An initialised database with `kb_chunks` emptied gets ingest only, and the customer rows are unchanged.
  - A failing step (unreachable database URL) exits non-zero and logs `component=init event=failed` with the step name.
- [x] **Green:** new `backend/db/init_db.py` (≤ 150 lines). It reuses `seed.seed()`, `apply_migrations.main()` logic and `rag.ingest.run()` without copying them, and has a `main()` returning an exit code.
- [x] **Refactor:** share the table-parsing helper. No change to `seed.py`, `apply_migrations.py` or `ingest.py` behaviour (u3 owns ingest pruning).

### Step 8: Skeleton check (FR11.6, BR4.1-BR4.5, NFR8.4, NFR8.10)
- [x] **Red:** `backend/tests/test_skeleton_check.py` drives the check's pure evaluation function with scripted event lists (no network, no LLM):
  - A grounded, approved, finished reply saying "30 days" passes.
  - "30-day window" passes.
  - A passage only from `faq.md` fails "not grounded".
  - No approved `check` event fails "not approved".
  - Checker off (from the `/api/llm` info) fails "checker is off".
  - `stopped` not `final` fails.
  - A missing "30 day" fails.
  - An `error` event fails, naming the message.
  - Readiness 503 fails, naming the missing servers.
  - Every failure is listed, not just the first.
- [x] **Green:** new `scripts/skeleton_check.py`, standard library only:
  - `evaluate(ready, llm_info, events) -> list[str]`, plus a thin HTTP runner with `/api/chat/start`, the SSE reader, a 120 s timeout, one retry after 10 s on rate-limit or temporary errors, and exit codes.
  - Prints no secrets.

### Step 9: Compose and image (FR3.1, BR2.4, BR3.3, NFR8.3)
- [x] `docker-compose.yml`:
  - New `init` service (backend image, `command: python db/init_db.py`, `depends_on: db: service_healthy`, `FASTEMBED_CACHE_PATH=/models`, `models` volume).
  - Backend gets the same volume and setting, `depends_on: init: service_completed_successfully`, and a healthcheck on `/health/ready` (`start_period: 180s`, `interval: 10s`, `timeout: 5s`, `retries: 3`).
  - Frontend gets `depends_on: backend: service_healthy`.
  - New named volume `models`.
- [x] `infra/backend.Dockerfile`: `HEALTHCHECK` targets `/health/ready` with `--start-period=180s --interval=10s`, matching Compose.

### Step 10: Verification script (W4)
- [x] New `scripts/verify.sh`:
  - Pre-flight: `.env` present, Docker running, Compose ≥ v2.20.
  - `docker compose up -d --build --wait`, with init and backend-ready durations printed (NFR8.1).
  - `docker compose exec -T -e DATABASE_URL_TEST=postgresql://support:support@db:5432/shop_test backend python -m pytest -q`.
  - Frontend `npm install --no-audit --no-fund && npm run typecheck && npm run build` in `frontend/`.
  - `python scripts/skeleton_check.py`.
  - Stops at the first failing step and names it.
  - Runs from any folder (resolves its own location).

### Step 11: Documentation and traceability
- [x] `docs/deployment.md` and `README.md`:
  - Replace `degraded` with the new readiness meaning.
  - Document `docker compose up` (init service, first-run timing, `models` volume, `docker compose down -v` to start over) and `bash scripts/verify.sh`.
- [x] `docs/ai-dlc/work-plan.md`: mark issues #6 (part) and #22 (part) in progress with the u1 tests named.
- [x] Write `code-summary.md` (files, tests, baseline, results) and `traceability.json` for this stage.

### Step 12: Unit run
- [x] Run the unit-scoped command (all six new and changed test files) green, then the full backend suite green (existing suite kept green).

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
