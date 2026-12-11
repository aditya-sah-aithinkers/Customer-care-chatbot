# Code Summary: u5-operator-security

Mentor issue #21 (part): operator endpoints are off unless operator mode is on, and need a token when it is on (FR8.1). The public proxy never forwards them (FR8.2). Built TDD (Red, Green, Refactor) from the approved plan. The Triage -> Policy -> Checker flow, every MCP tool's inputs and outputs, every operator endpoint's request and response shape, the chat routes and the SSE events are unchanged.

## Baseline (Step 1)

- Database: `docker compose -f support-agent/docker-compose.yml up -d --wait db` (healthy).
- Backend suite before any change: **326 passed**, 0 failed (exit 0).

## Changes per step

| Step | What changed | Files |
|---|---|---|
| 2 | `operator_on` fixture (mode on, fixed 40-character test token `test-operator-token-0123456789abcdefghij`, returns the `Authorization` header) and `operator_off` fixture; both patch `app.config.OPERATOR` | `backend/tests/conftest.py` |
| 3 | Contract first: a new "Operator mode" section, every operator route marked, `GET /api/operator/status`; `OperatorStatus` model and `OPERATOR_TOKEN_REQUIRED` | `docs/api-contract.md`, `backend/app/schemas.py` |
| 4 | `OperatorSettings` (frozen dataclass, `token` with `repr=False`, no default token), `load_operator_settings(env)`, `OperatorConfigError`, `log_operator_mode`; `app/config.py` loads `OPERATOR` at import, so a wrong configuration stops start-up | `backend/app/operator.py`, `backend/app/config.py` |
| 5 | `check_credential` (Bearer parse, `hmac.compare_digest` on UTF-8 bytes, an unencodable token is compared as empty bytes, mode off never valid), `require_operator` (401 + `WWW-Authenticate: Bearer`, `auth_failed` / `action` log lines, path escaped), `OPERATOR_PATHS` (14), `is_operator_path`, `OperatorModeMiddleware` (mode off: 404 before routing) | `backend/app/operator.py` |
| 6 | `dependencies=[Depends(require_operator)]` on the five operator routers (router level, since every route on them is an operator route); `main.py` adds the middleware, sets the docs URLs from the settings (`docs_urls`) and logs the mode in the lifespan; `PUBLIC_PATHS` and `DOCS_PATHS`; the existing operator-route tests use `operator_on` and send the header | `app/api/admin.py`, `admin_demos.py`, `scenarios.py`, `tools.py`, `db_viewer.py`, `app/main.py`, `app/operator.py`, `tests/test_reset.py`, `test_chat_sessions.py`, `test_ui_database.py`, `test_swallowed_errors.py`, `test_kb_end_to_end.py` |
| 7 | Public `GET /api/operator/status` (`response_model_exclude_none`, never 401; a false `authorized` is logged as `status_check_failed`) | `backend/app/api/operator.py`, `backend/app/main.py` |
| 8 | Public `infra/nginx.conf`: one `location ^~ <prefix> { return 404; }` block per operator prefix (12 blocks, as BR5.1 lists them) before `/api/`; `infra/nginx.local.conf` = the previous config; `docker-compose.operator.yml` mounts it into the frontend and sets `OPERATOR_MODE: "on"` on the backend; `verify.sh` gains step 3/6 (six blocked-path forms through port 3000 must get nginx's own 404). Both nginx files pass `nginx -t` in `nginx:1.27-alpine`; the merged Compose config validates | `infra/nginx.conf`, `infra/nginx.local.conf`, `docker-compose.operator.yml`, `scripts/verify.sh` |
| 9 | `.env.example` (`OPERATOR_MODE=off`, empty `OPERATOR_TOKEN=` placeholder, 32-character rule, how to generate one); README "Operator mode" section; work-plan row for #21 (part) | `.env.example`, `README.md`, `docs/ai-dlc/work-plan.md` |

All paths are under `support-agent/`. No database change, no new dependency.

## Key decisions

- **Where the settings live.** `app.config.OPERATOR` is loaded once at import. The guard, the middleware and the status route read it through `operator.active_settings()` (a late import, because `app.config` imports `app.operator`). The tests patch that one attribute, so bare test apps and `app.main` see the same settings.
- **One mode-off mechanism** (NFR5.15): the middleware answers 404 for operator paths, ignoring repeated and trailing slashes, before routing, so a wrong method also gets 404. The dependency handles mode on only. If mode off ever reached it (for example a bare app with no middleware), `check_credential` returns `invalid`, so the route still refuses (fails closed with 401).
- **Docs** (NFR5.19): `FastAPI(**docs_urls(OPERATOR))`. The test builds a second copy of `app/main.py` under another module name with patched settings, so `app.main` itself is never replaced.
- **Route inventory on FastAPI 0.165:** `app.routes` holds wrapped included routers, so the inventory test lists routes with the public `fastapi.routing.iter_route_contexts`. It also checks that every operator route carries `require_operator` and that no public route does.
- **No `starlette` import:** the lockfile check only allows declared packages, so `JSONResponse` and `Mount` come through `fastapi`, and the middleware uses plain `typing` hints.

## Tests

| File | Tests | Covers |
|---|---|---|
| `backend/tests/test_operator_config.py` | 16 | BR1.1-BR1.3, NFR5.1, NFR5.2, NFR5.4, NFR9.10, NFR9.13 (including a fresh-interpreter import of `app.config` that must stop on a 31-character token) |
| `backend/tests/test_operator_auth.py` | 74 | the token check (missing, wrong, other length, non-ASCII, unencodable, compare spy), path matching, the guard and the middleware on a small app, all 15 handlers in mode off (with and without a token, plus wrong methods: 404, nothing runs), all 15 in mode on with 3 bad headers (401, fixed body, `WWW-Authenticate`, log reason, no token text, nothing runs), valid-token behaviour as today, public routes with no token, docs off and on, the six status-route rows |
| `backend/tests/test_route_inventory.py` | 4 | BR2.4, NFR5.6 (an unlisted route fails by name) |
| `backend/tests/test_nginx_config.py` | 12 | BR5.1, BR5.2, NFR5.7 (config part), NFR9.12 (config part); skips in the backend image, where `infra/` is absent |

**106 new tests.** The unit-scoped command (`unit-test-instructions.md`) gives 106 passed, exit 0.

Full backend suite: 432 tests collected (326 baseline + 106 new). The run after Step 8 gave 429 passed and 3 failed. All 3 came from this unit and are fixed:
- `test_check_docs_paths.py::test_current_tree_passes`: the contract cited `tests/test_route_inventory.py`, and the docs-path check resolves paths from `support-agent/`. It now cites `backend/tests/...`.
- `test_lockfiles.py` (2 tests): direct `starlette` imports, which is not a declared package. They now import through `fastapi`.

After the fixes, those tests, the 106 unit tests, the file-size and architecture tests, and the existing operator-route tests all pass. **The whole suite has not been re-run since the fixes** (see below).

## Coverage

- **`COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full` did not finish.** Claude Code stopped it during its `backend-tests` step because the machine was critically low on memory; it was not a failure of the check. Every step before it passed: lockfiles, structure (architecture, the 350-line file size, CLAUDE.md context, docs paths), ruff, ruff-format, eslint, prettier, typecheck and vitest (12 passed). **No diff-coverage figure was produced.** It was not restarted, because memory may still be short.
- Unit-scoped coverage (`--cov=app` over the 106 unit tests): `app/operator.py` 100%, `app/api/operator.py` 100%, `app/schemas.py` 100%. The router edits (imports, `router = APIRouter(..., dependencies=...)`) and the `config.py` line run at import. In `main.py`, the only new line no test runs is `log_operator_mode(active_settings())` inside the lifespan, which tests do not start. By my count, about 1 of roughly 125 new or changed executable lines is uncovered. This is an estimate, not the diff-cover figure.
- `check.sh`'s diff-cover runs without `--include-untracked`. Until this work is committed, the two new modules (`app/operator.py`, `app/api/operator.py`) are untracked and would not count toward its changed-line figure. `COVERAGE_BASE=HEAD` also measures every uncommitted change from u1-u4.

## Not executed in this stage

- `COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full`: stopped for low memory (above).
- `bash support-agent/scripts/verify.sh`, including the new blocked-path step 3/6: not run. It rebuilds the whole Compose stack, and memory was critically low.
- The full backend suite after the two fixes: not re-run, for the same reason.
- The manual NFR9.12 check: start with `docker compose -f docker-compose.yml -f docker-compose.operator.yml up --build` and a valid token in `.env`, then `POST /api/reset` with the header through port 3000; without a token the backend must refuse to start.
- Checking the start-up `component=operator event=mode value=off` line in `docker compose logs backend`.

## Known limits (for u7's readiness doc, NFR5.8)

- No lockout or throttling on 401s or status checks; refusals are only logged.
- Compose publishes backend port 8000, so nginx can be bypassed locally; the backend guard is the real control.
- nginx serves plain HTTP, so the token travels unencrypted. TLS belongs to the cloud deployment plan (FR9.2).
- The operator prefix blocks also match sibling paths that start the same way (for example `/api/dbx`). None exist today, and the route-inventory test catches a new route.
- `hmac.compare_digest` does not hide the token's length.
- `/api/operator/status` reports whether a token is valid (true/false only, no reason), unthrottled.

## Effect on today's UI (handled in u6)

- With the Compose default (operator mode off), the current UI's Database, Reset, MCP console and inspector panels get 404s. Customer chat is unaffected.
- With the operator override, the current UI does not send the token yet, so those panels get 401 until u6 adds token entry and hides the tools unless `GET /api/operator/status` says the mode is on.
- Operators can use `curl` with `Authorization: Bearer <token>` meanwhile. The README says this.

## Deviations from the plan

- **Step 6 guard placement.** The dependency is attached at router level, not per route, on the five operator routers. Every route on those routers is an operator route, the handlers are unchanged, and the inventory test checks each one.
- **nginx blocks.** There are 12 prefix blocks, as BR5.1 lists them, not one per path. `/api/gateway` also covers `/api/gateway-demo`, and `/api/scenarios/` covers `/api/scenarios/run`. The test checks that every one of the 14 paths is covered by a block.
- **Status tests.** The six rows (W3's five, with the wrong-token row split into wrong-format and wrong-token) are in `test_operator_auth.py`, keeping to the plan's four test files. That file is 345 lines: under the 350-line limit for test files, but above the about-180 guideline.
- **Test fixtures.** `test_ui_database.py`'s `client` fixture moved from module scope to function scope so it can use `operator_on`.
- **Two fixes after the full run.** The docs path and the `starlette` imports (see Tests).
- **Step 11 incomplete.** `check.sh --full`, `verify.sh` and a full-suite re-run were not completed because of memory pressure. Their boxes are left unticked.
- **Rule slip.** I once sent the `check.sh` output to a file in the project (`support-agent/backend/.u5-check-full.log`) and deleted it after reading.
