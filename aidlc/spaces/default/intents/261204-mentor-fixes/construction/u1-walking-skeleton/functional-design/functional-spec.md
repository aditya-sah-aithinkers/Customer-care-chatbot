# Functional Specification: u1-walking-skeleton

Unit: U1 `u1-walking-skeleton` (service), as defined in `inception/units-generation/unit-of-work.md`. Requirements (from `requirements.md`): FR3.1, FR5.1, FR5.2, FR11.6, NFR4, NFR8, NFR9 (start-up and health logs). Answers: `functional-design-questions.md` Q1-Q3.

**Not changed by this unit:** the Triage → Policy → Checker flow, every MCP tool's inputs and outputs, and every REST/SSE payload except `/health/ready`'s status code and body (contract updated first in `docs/api-contract.md`).

## Workflows

### W1. Start the stack (`docker compose up`)
1. The database container starts and becomes healthy.
2. The one-shot init step starts in the backend image (BR3.3), with the shared embedding-model volume mounted (BR3.4).
3. Init reads `DatabaseInitState`.
4. If the shop schema is absent: seed with schema, then apply all migrations in name order (BR3.1). Otherwise it leaves shop data alone.
5. If `kb_chunks` is empty: ingest the policy documents (BR3.2). Otherwise it leaves the knowledge base alone.
6. Init exits 0. On any failure it logs the failing step and exits non-zero, and the backend does not start (BR3.3).
7. The backend starts, computes `BackendRoot`/`ProjectRoot` (BR1.1), loads `.env` (BR1.3), and starts each MCP server from `BackendRoot` (BR1.2). Each one's result is recorded (BR2.1).
8. The backend's container health probe calls `/health/ready` (BR2.4). The backend becomes healthy when the database and all five servers are up.
9. The frontend starts after the backend is healthy.

### W2. Readiness probe (`GET /health/ready`)
1. Probe the database with a short timeout (BR2.3).
2. Collect `McpServerStatus` for every configured server. `missing` = names not up.
3. If the database is up and `missing` is empty: 200 `{ready: true, database: "up", servers}`.
4. Otherwise: 503 `{ready: false, database, servers, missing}` (BR2.2).

`/health/live` is unchanged: 200 while the process runs.

### W3. Skeleton check (scripted, from the host)
1. GET `/health/ready`. If not 200, fail with the missing servers or the database state (BR4.1). Stop.
2. POST `/api/chat/start` for `ravi@example.com` and get a session id.
3. POST `/api/chat/stream` with "How long do I have to return an item?" and read every SSE event until the stream ends (with an overall timeout).
4. Record each `tool_end` for `search_policy`: did its result contain at least one passage with source `returns_and_refunds.md`? (BR4.2)
5. Record whether a `check` event had `approved: true`, and the final `reply` event's `stopped` value (BR4.3).
6. Check that the reply text mentions 30 days (BR4.4).
7. Print every failed condition and exit 1, or print "skeleton check passed" with the reply excerpt and exit 0 (BR4.5).

An `error` event, an HTTP error, or the timeout is reported as a failure naming what happened.

### W4. Verify a completed unit (`bash support-agent/scripts/verify.sh`)
The intent's recorded verification command. U1 creates it, and U2 extends it with lint, coverage and frontend tests.
0. Fail at once with a clear message when `support-agent/.env` is missing (copy `.env.example`), when Docker is not running, or when Compose is older than v2.20 (needed for `--wait` with a one-shot init service that exits 0).
1. `docker compose up --build --wait` from `support-agent/` (W1, waits on health).
2. Run the backend test suite inside the backend container against the test database, overriding `DATABASE_URL_TEST` to `postgresql://support:support@db:5432/shop_test` (the `.env` value points at 127.0.0.1, which the container cannot reach). Never the demo database.
3. Run the frontend typecheck and build.
4. Run the skeleton check (W3).
5. Stop at the first failing step and exit non-zero with its name.

## State Machines

### McpServerStatus
| From | Event | To |
|---|---|---|
| (none) | start attempted, succeeded | up |
| (none) | start attempted, raised | down (error recorded, logged) |
| up / down | manager restart (Reset) | re-evaluated as above |

### Backend container health
`starting` → (`/health/ready` = 200) → `healthy`; `healthy` → (ready ≠ 200 for 3 probes) → `unhealthy`.

## Entity-Relationship View (derived from entities.md)

```mermaid
erDiagram
    BackendRoot ||--|| McpServerConfig : holds
    McpServerConfig ||--o{ McpServerStatus : "one per server"
    ReadinessReport ||--o{ McpServerStatus : lists
    DatabaseInitState ||--|| EmbeddingModelCache : "ingest uses"
    SkeletonCheckRun }o--|| ReadinessReport : reads
```

Text: BackendRoot holds the server config; each configured server has one status; the readiness report lists the statuses; the init step's ingest uses the shared model cache; each skeleton check run reads the readiness report.

## Rules Summary (derived from rules.md)

- Roots and working folders: BR1.1-BR1.3.
- Visible failures and honest readiness: BR2.1-BR2.4.
- First-run-only init, shared model cache: BR3.1-BR3.4.
- Skeleton check pass conditions: BR4.1-BR4.5.

## Error Handling and Edge Cases

| Case | Behaviour |
|---|---|
| `servers.json` missing | Error logged with the expected path; all servers down; ready = 503 (BR1.1, BR2.2) |
| One MCP server crashes on start | That server down with error; others up; ready = 503 naming it (BR2.1, BR2.2) |
| Database slow or down | ready = 503 `database: down` within 2 s (BR2.3) |
| Init re-run on populated database | No seed, no migration, no ingest; exits 0 (BR3.1, BR3.2) |
| Init fails (e.g. database refused) | Non-zero exit; backend not started; compose shows the failed service (BR3.3) |
| Init stopped earlier between seed and migrations (some expected tables missing) | Treated as not initialised: seed with schema + all migrations again (BR3.1) |
| Fully initialised database with `kb_chunks` empty | Shop data kept; ingest runs (BR3.1, BR3.2) |
| Embedding cache volume empty | First ingest downloads the model into the volume; the knowledge server reuses it (BR3.4) |
| `AGENT_CHECKER=off` in `.env` | Skeleton check fails "checker is off" (BR4.3) |
| Reply says "30-day window" | Accepted by the 30-day match (BR4.4) |
| `.env` missing | `verify.sh` stops before Compose with "copy .env.example to .env" |
| No network on first run (model download) | Init fails at ingest with the download error; re-run after network returns |
| LLM provider error during the skeleton check | `llm_error`/`error` event → check fails naming the provider error (BR4.5) |
| Reply approved but grounded in another document | Fails "not grounded" (BR4.2) |

## Contract Changes

Only `/health/ready`. It returns 503 (was 200 "degraded") when a server is missing, and 503 with the same body shape (not `{detail}`) when the database is down. `status` stays, with the values `ready` | `not_ready` (was `ready` | `degraded`). The body gains `ready` and `missing` (BR2.2). Updated first: `docs/api-contract.md` and `backend/app/schemas.py`. Then the docs and tests that describe `degraded`: `tests/test_api_structure.py`, `docs/deployment.md`, and the README health section. No chat, SSE, admin or MCP payload changes.

## Compose Changes

- Init service: the backend image runs the init script. It has `FASTEMBED_CACHE_PATH` on the shared `models` volume, and `depends_on: db (service_healthy)`.
- Backend: the same volume and setting, and `depends_on: init (service_completed_successfully)`. Its health check calls `/health/ready` with `start_period: 180s`, `interval: 10s`, `retries: 3`.
- Frontend: `depends_on: backend (service_healthy)`.
- `env_file: .env` stays required. `verify.sh` and the README tell the user to copy `.env.example`.
- The LLM provider must be reachable from the container. The configured providers (Gemini, Groq) are hosted. A host-local Ollama is out of scope for the skeleton.

## Decisions

- **D1 First-run-only init** (Q1): seed and migrations run only on a database with no shop schema. Re-running them would wipe demo state, because `schema.sql` and migration `002` drop tables. Alternative rejected: reseed on every start (loses the last session's state).
- **D2 Shared model volume** (Q2): one download, reused by ingest and query embedding. Alternative rejected: baking the model into the image (bigger image, slower builds).
- **D3 Skeleton check reads existing SSE events** (Q3, Units R-03): `check`, `tool_end` and `reply` already carry what is needed, so no API change. Alternative rejected: a new diagnostics endpoint (an API change for test-only use).
- **D4 Container health uses readiness**, not liveness. It makes `docker compose up --wait` mean "really usable". A missing MCP server then makes the container unhealthy instead of silently degraded.
