# Business Rules: u1-walking-skeleton

```yaml
rules:
  - id: BR1.1
    statement: BackendRoot is the folder that contains the app package (support-agent/backend/ locally, /app in the image); ProjectRoot is BackendRoot's parent. Today both are computed one level too high (support-agent/ locally, / in the image).
    category: constraint
    applies_to: BackendRoot, ProjectRoot
    trigger: configuration load
    logic: IF the app package sits at <X>/app THEN BackendRoot = <X> AND ProjectRoot = parent of <X>; the optional static frontend mount looks in ProjectRoot/frontend/dist and is simply skipped when absent (as in the image, where nginx serves the UI)
    violation: start-up logs an error naming the expected servers.json path and every server is reported down
    source: FR5.1
  - id: BR1.2
    statement: Every MCP server process and every Reset script runs with BackendRoot as its working folder.
    category: constraint
    applies_to: McpServerStatus
    trigger: server start, Reset
    logic: IF a subprocess is started by the web app THEN its working folder is BackendRoot
    violation: the server is marked down with the start error
    source: FR5.1
  - id: BR1.3
    statement: The environment file is looked up in BackendRoot, then ProjectRoot, then the process environment.
    category: constraint
    applies_to: ProjectRoot
    trigger: configuration load
    logic: IF BackendRoot/.env exists THEN load it ELSE IF ProjectRoot/.env exists THEN load it ELSE use the process environment
    violation: none (missing file is allowed)
    source: FR5.1
  - id: BR2.1
    statement: A server that fails to start is recorded down with its error, and the failure is logged with the server name.
    category: policy
    applies_to: McpServerStatus
    trigger: server start
    logic: IF starting a configured server raises THEN state = down, error = short message, log component=mcp event=start_failed
    violation: n/a
    source: FR5.2, NFR9
  - id: BR2.2
    statement: The service is ready only when the database answers and every configured MCP server is up.
    category: policy
    applies_to: ReadinessReport
    trigger: GET /health/ready
    logic: IF database up AND missing is empty THEN HTTP 200 body {status: "ready", ready: true, database: "up", servers, missing: []} ELSE HTTP 503 with the same body shape, status "not_ready", ready false, database "up"|"down", servers (empty when the manager never started) and missing names; the body is never the generic {detail} error shape
    violation: HTTP 503
    source: FR5.2, NFR4
  - id: BR2.3
    statement: The readiness answer is produced within 2 seconds; a database probe that takes longer counts as database down.
    category: constraint
    applies_to: ReadinessReport
    trigger: GET /health/ready
    logic: IF the database probe has not answered within its timeout THEN database = down
    violation: HTTP 503
    source: NFR4
  - id: BR2.4
    statement: The backend container's health check uses readiness, so Compose waits for a fully started backend.
    category: policy
    applies_to: ReadinessReport
    trigger: container health probe
    logic: IF /health/ready is not 200 THEN the container is unhealthy; probes start after a start period long enough for model load and five server starts (180 s), then every 10 s; the frontend waits for the backend to be healthy
    violation: dependent services and `--wait` do not report success
    source: FR3.1, FR5.2
  - id: BR3.1
    statement: The init step creates and seeds the database only when it is not fully initialised; a database is fully initialised when every table that schema.sql and the migrations create exists.
    category: policy
    applies_to: DatabaseInitState
    trigger: docker compose up (init step)
    logic: IF any expected table is missing (brand-new database, or an earlier init that stopped between seed and migrations) THEN run seed with schema, then all migrations in name order ELSE leave shop tables and migrations untouched. The expected table list is read from the CREATE TABLE statements in schema.sql and the migration files, so a new migration extends it automatically
    violation: n/a
    source: FR3.1
  - id: BR3.2
    statement: The init step ingests the policy documents only when the knowledge base is empty.
    category: policy
    applies_to: DatabaseInitState
    trigger: docker compose up (init step)
    logic: IF knowledge_rows = 0 THEN run ingest ELSE leave kb_chunks untouched
    violation: n/a
    source: FR3.1
  - id: BR3.3
    statement: The backend starts only after the init step completed successfully; a failed init step stops the start-up and is reported.
    category: policy
    applies_to: DatabaseInitState
    trigger: docker compose up
    logic: IF the init step exits non-zero THEN the backend does not start and the init log names the failing step
    violation: compose reports the init service failed
    source: FR3.1
  - id: BR3.4
    statement: The embedding model is stored once on a shared volume used by the init step and the backend.
    category: constraint
    applies_to: EmbeddingModelCache
    trigger: first ingest, first question
    logic: the cache folder is set by one environment setting (FASTEMBED_CACHE_PATH) given to the init step and the backend and passed explicitly to the embedding model as its cache folder; IF the model is present there THEN reuse it ELSE download it there
    violation: n/a
    source: FR3.1, NFR8
  - id: BR4.1
    statement: The skeleton check passes only when the service is ready with all five MCP servers up.
    category: validation
    applies_to: SkeletonCheckRun
    trigger: skeleton check run
    logic: IF /health/ready is not 200 THEN fail "not ready" naming each missing server
    violation: outcome = fail
    source: FR11.6
  - id: BR4.2
    statement: The answer must be grounded in a stored passage from the returns policy.
    category: validation
    applies_to: SkeletonCheckRun
    trigger: skeleton check run
    logic: IF no search_policy call in the stream returned at least one passage whose source is returns_and_refunds.md THEN fail "not grounded"
    violation: outcome = fail
    source: FR11.6
  - id: BR4.3
    statement: The checker must approve the reply and the reply must finish normally.
    category: validation
    applies_to: SkeletonCheckRun
    trigger: skeleton check run
    logic: IF no check event with approved = true OR the reply's stopped value is not final THEN fail naming which; IF the stack reports the checker is off (GET /api/llm) THEN fail "checker is off: the skeleton needs AGENT_CHECKER on" instead of a misleading "not approved"
    violation: outcome = fail
    source: FR11.6
  - id: BR4.4
    statement: The reply must state the 30-day return window.
    category: validation
    applies_to: SkeletonCheckRun
    trigger: skeleton check run
    logic: IF the reply text does not match "30" followed by optional spaces or a hyphen and "day" (case-insensitive; matches "30 days", "30-day", "30 Days") THEN fail "answer does not state the return window"
    violation: outcome = fail
    source: FR11.6
  - id: BR4.5
    statement: The check reports every failed condition, exits non-zero on failure, and never prints secrets.
    category: policy
    applies_to: SkeletonCheckRun
    trigger: skeleton check run
    logic: IF failures is not empty THEN print each and exit 1 ELSE print pass and exit 0; the whole chat exchange has a 120 s timeout; a provider rate-limit or temporary error is retried once after 10 s, then reported
    violation: n/a
    source: FR11.6, NFR9
```

| Rule | Summary | Source |
|---|---|---|
| BR1.1 | Backend and project roots computed from the app package's real location | FR5.1 |
| BR1.2 | MCP servers and Reset scripts run from the backend root | FR5.1 |
| BR1.3 | `.env` lookup order unchanged in effect | FR5.1 |
| BR2.1 | Failed server start recorded and logged | FR5.2, NFR9 |
| BR2.2 | Ready = database up and all MCP servers up, else 503 | FR5.2, NFR4 |
| BR2.3 | Readiness answers within 2 s | NFR4 |
| BR2.4 | Container health uses readiness | FR3.1, FR5.2 |
| BR3.1 | Seed and migrate only a brand-new database | FR3.1 |
| BR3.2 | Ingest only an empty knowledge base | FR3.1 |
| BR3.3 | Backend waits for a successful init | FR3.1 |
| BR3.4 | Embedding model cached once on a shared volume | FR3.1, NFR8 |
| BR4.1-BR4.5 | Skeleton check pass conditions and reporting | FR11.6 |
