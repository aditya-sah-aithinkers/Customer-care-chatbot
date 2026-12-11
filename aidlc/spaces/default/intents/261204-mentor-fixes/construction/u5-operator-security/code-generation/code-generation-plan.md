# Code Generation Plan: u5-operator-security

## Summary

- **Builds:**
  - Operator mode (`OPERATOR_MODE`, off by default) and an operator token (`OPERATOR_TOKEN`, 32+ characters) read from the environment, with a start-up refusal when they are wrong.
  - With mode off, a 404 for all 14 operator paths (any method) and the API docs turned off.
  - With mode on, a 401 without a valid `Authorization: Bearer` token, compared in constant time, and logging that never includes the token.
  - A public `GET /api/operator/status` route.
  - A public nginx config that answers 404 for the operator paths, plus a local nginx config and a Compose override for operator use.
- **Touches:**
  - New: `backend/app/operator.py` (settings, guard, middleware, path list) and `backend/app/api/operator.py` (status route).
  - Changed: `backend/app/main.py` (wiring only), `backend/app/config.py`, `backend/app/schemas.py`, and the operator routers `app/api/admin.py`, `admin_demos.py`, `scenarios.py`, `tools.py` and `db_viewer.py` (adding the dependency only).
  - Infra: `infra/nginx.conf`, new `infra/nginx.local.conf`, new `docker-compose.operator.yml`.
  - Config and docs: `.env.example`, `docs/api-contract.md`, `README.md`, `scripts/verify.sh`, `docs/ai-dlc/work-plan.md`.
  - New tests: `backend/tests/test_operator_auth.py`, `test_operator_config.py`, `test_route_inventory.py`, `test_nginx_config.py`.
  - Changed tests: a `conftest.py` fixture that turns operator mode on, used by the existing tests that call operator routes.
- **Tests:** about 45 new pytest tests:
  - parametrised route tests;
  - settings tests;
  - a route-inventory test;
  - an nginx config-parse test;
  - blocked-path requests through the running stack in `verify.sh`.

**Ground rules**
- All paths are under `support-agent/` unless they start with `aidlc/`. There are no database changes and no new dependency.
- Not changed: the Triage -> Policy -> Checker flow, every MCP tool's inputs and outputs, every operator endpoint's request and response shape, the chat routes and the SSE events.
- `docs/api-contract.md` and `schemas.py` are updated first, in Step 3.
- Everything is built TDD (Red -> Green -> Refactor) with the test-driven-development skill. Every unexpected failure goes through systematic debugging.

Traceability: FR8.1 (BR1.1-BR4.1) and FR8.2 (BR5.1, BR5.2) from `functional-design/rules.md` and `functional-spec.md`; NFR5.1-NFR5.19, NFR9.10-NFR9.14 and NFR1.1 from `nfr-requirements/`.

**Effect on today's UI (handled in u6):** with the Compose default (mode off), the current UI's Database, Reset, MCP console and inspector panels get 404s. Customer chat is unaffected. u6 hides these tools unless `GET /api/operator/status` says mode is on and a token is set. Until then, operators run `docker compose -f docker-compose.yml -f docker-compose.operator.yml up` with a token in `.env`; the current UI does not send the token yet, so its operator panels still answer 401 until u6. This is recorded in `code-summary.md` and README.

## Steps

### Step 1: Brownfield baseline (no code change)
- [x] Start the database: `docker compose -f support-agent/docker-compose.yml up -d --wait db`.
- [x] Run the backend suite and record the totals in `code-summary.md`: `cd support-agent/backend && ../.venv/Scripts/python -m pytest -q -p no:warnings`.

### Step 2: Test runner ready
- [x] Confirm the unit-scoped command in `unit-test-instructions.md` runs.
- [x] Add an `operator_on` fixture to `backend/tests/conftest.py`:
  - it sets mode on with a 40-character test token and returns the auth header;
  - it reloads or patches the operator settings so the app sees them.
- [x] Add an `operator_off` fixture.
- [x] List the existing tests that call operator routes (`test_reset.py`, `test_tools.py`, `test_ui_database.py`, demo and scenario tests, the Step 12 tests in `test_chat_sessions.py`). They will use `operator_on` and send the header once the guard lands (Step 6).

### Step 3: Contract first (API docs and schema)
- [x] `docs/api-contract.md`:
  - a new "Operator mode" section: the `OPERATOR_MODE` and `OPERATOR_TOKEN` rules, the `Authorization: Bearer` header, 404 when off (any method), 401 `{ detail: "Operator token required." }` with `WWW-Authenticate: Bearer` when on without a valid token, and the API docs turned off when mode is off;
  - every operator route marked "operator";
  - `GET /api/operator/status` -> `{ enabled, authorized? }`, never 401.
- [x] `backend/app/schemas.py`: an `OperatorStatus` model (`enabled: bool`, `authorized: bool | None`, with `authorized` left out when it is None) and the `OPERATOR_TOKEN_REQUIRED` message constant.

### Step 4: Operator settings (configuration; `app/operator.py`, `app/config.py`)
- [x] **Red:** `backend/tests/test_operator_config.py`:
  - unset or `off` gives mode off; `on` with a 40-character token gives mode on (BR1.1);
  - `on` with a 31-character token, with an empty token and with no token each raise a config error naming `OPERATOR_TOKEN` and "32", and the message never contains the value (BR1.2, NFR5.2);
  - `OPERATOR_MODE=maybe` raises naming `OPERATOR_MODE` (BR1.1);
  - `repr()` and `str()` of the settings do not contain the token (NFR5.4);
  - start-up logs `component=operator event=mode value=on|off` once, and `event=config_invalid variable=<name>` on refusal (NFR9.13);
  - there is no default token value (NFR5.1).
- [x] **Green:** an `OperatorSettings` dataclass with `token` as `field(repr=False)`; `load_operator_settings(env=os.environ)`; `app/config.py` loads it at import so a bad config stops start-up.
- [x] **Refactor** while green.

### Step 5: Token check and guard (business logic; `app/operator.py`)
- [x] **Red:** in `backend/tests/test_operator_auth.py`, unit tests for `check_credential(header, settings)`:
  - missing header -> `missing`; `Basic abc` -> `missing`; `Bearer` alone -> `missing`;
  - wrong token -> `invalid`; token of a different length -> `invalid`; non-ASCII token -> `invalid`, with no exception (NFR5.3);
  - right token -> `valid`;
  - the compare uses `hmac.compare_digest` (checked with a spy).
- [x] **Green:** `check_credential`, and the `require_operator` dependency: mode on with `missing` or `invalid` raises 401 with the fixed body and `WWW-Authenticate: Bearer`, logs `event=auth_failed path=<path> reason=<...>`; with `valid` it logs `event=action path=<path>` (BR2.2, BR3.1).
- [x] Add `OPERATOR_PATHS`, the one list of the 14 operator paths (with `/api/db/{name}` matched as a prefix).
- [x] Add a mode-off middleware: when mode is off, any request whose path is in `OPERATOR_PATHS` gets 404 `{ "detail": "Not Found" }` before routing (BR2.1, NFR5.15).

### Step 6: Guard the operator routes (API; routers and `main.py`)
- [x] **Red:** in `test_operator_auth.py`, parametrised over every method and path in `OPERATOR_PATHS`:
  - mode off, with and without a token: 404 `Not Found`, and a wrong method (for example `GET /api/reset`) also gets 404 (NFR5.5);
  - mode on, no header, a non-Bearer header or a wrong token: 401, the fixed body, the `WWW-Authenticate` header, an `auth_failed` log line with the reason, and no token text in any captured log (NFR5.4, NFR9.14);
  - a refused request runs nothing: the stubbed Reset `run_command`, `db_connect` and `call_mcp_tool` fail the test if called (NFR5.11);
  - mode on with a valid token: `/api/reset` (stubbed steps), `/api/call`, `/api/db`, `/api/db/orders`, `/api/gateway` (GET and POST) and `/api/tools` answer as today, and `event=action` is logged (BR2.3);
  - the chat routes, `/api/customers`, `/api/llm` and `/health/*` work with mode on and no token (NFR9.11);
  - with mode off, `/docs`, `/redoc` and `/openapi.json` answer 404; with mode on they answer 200 (NFR5.9).
  `backend/tests/test_route_inventory.py`: every route in `app.routes` is either in `OPERATOR_PATHS` or in the public list; an unclassified route fails and names itself (BR2.4, NFR5.6).
- [x] **Green:**
  - add `dependencies=[Depends(require_operator)]` to the operator routes in `admin.py`, `admin_demos.py`, `scenarios.py`, `tools.py` (all its routes) and `db_viewer.py`; the handlers themselves do not change;
  - in `main.py`, add the middleware and set the docs URLs from the settings (wiring only);
  - move the existing operator-route tests onto `operator_on` and send the header.
- [x] **Refactor:** `app/operator.py` stays under 180 lines.

### Step 7: Status route (API; `app/api/operator.py`)
- [x] **Red:** the five rows of the functional spec's W3 table. The response is never 401. A wrong token logs `event=status_check_failed` with no token text. `authorized` is left out when no header is sent (BR4.1).
- [x] **Green:** the `GET /api/operator/status` router, included in `main.py` and listed as public in the inventory.

### Step 8: Proxy configs (`infra/`, Compose)
- [x] **Red:** `backend/tests/test_nginx_config.py` parses `infra/nginx.conf` as text and checks:
  - every path in `OPERATOR_PATHS` has a `location ^~ <path>` block that returns 404 with no `proxy_pass`;
  - these blocks come before the generic `/api/` block;
  - `/api/chat/`, `/api/customers`, `/api/llm`, `/api/operator/status` and `/health/` are still forwarded;
  - `infra/nginx.local.conf` has no 404 blocks and forwards `/api/`;
  - `docker-compose.operator.yml` mounts `nginx.local.conf` into the frontend service and sets `OPERATOR_MODE=on` on the backend;
  - `docker-compose.yml` uses `nginx.conf`.
- [x] **Green:** write `nginx.conf` (blocks added), `nginx.local.conf` (today's config) and `docker-compose.operator.yml`. The frontend image keeps `nginx.conf` as its default.
- [x] Add a step to `scripts/verify.sh`, after the stack is up: `/api/reset`, `/api/reset/`, `/api/reset?x=1`, `/api/%72eset`, `/api//reset` and `/api/db/orders` through the frontend port each answer 404, and the chat skeleton check still passes (NFR5.7, FR8.2).

### Step 9: Environment and docs
- [x] `.env.example`: `OPERATOR_MODE=off` and an `OPERATOR_TOKEN=` placeholder, with a comment giving the 32-character rule and how to generate a token. No real value.
- [x] `README.md`: how to turn operator mode on (`.env` plus the Compose override), and what the UI does until u6.
- [x] `docs/ai-dlc/work-plan.md`: mark #21 (part) in progress with the tests named.
- [x] Record the known limits for u7's readiness doc in `code-summary.md`: no throttling, port 8000 published, plain HTTP, and the length of the token is not hidden (NFR5.8).

### Step 10: Records
- [x] Write `code-summary.md`, `source-manifest.json` (explicit file paths only) and `traceability.json`.

### Step 11: Unit run and full check
- [ ] Run the unit-scoped command green and the full backend suite green.
- [ ] Run `COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full` green and record the diff-coverage figure (80% floor on changed lines).
- [ ] Run `bash support-agent/scripts/verify.sh` green, including the new blocked-path step.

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

Layers that do not apply:
- data model / database behaviour and repository / data access: no data change;
- frontend behaviour: the UI side is in u6.

Configuration is Step 4, business logic Step 5, the API Steps 6-7, and environment and build configuration Steps 8-9.
