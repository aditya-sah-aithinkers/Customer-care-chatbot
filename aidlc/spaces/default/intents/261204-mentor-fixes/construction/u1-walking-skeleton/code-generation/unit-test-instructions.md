# Unit Test Instructions: u1-walking-skeleton

## Framework and setup
- pytest (existing, configured in `support-agent/backend/pyproject.toml`: `pythonpath = ["."]`, `testpaths = ["tests"]`), run with the project virtualenv `support-agent/.venv`.
- Database tests use the `shop_test` database. `tests/conftest.py` creates it when missing and refuses any name not ending in `_test`. Start Postgres first: `docker compose -f support-agent/docker-compose.yml up -d db`.
- `DATABASE_URL_TEST` comes from `support-agent/.env` (127.0.0.1:5432, the published Compose port) when run from the host.
- `EMBEDDING_PROVIDER=hash` is forced by `conftest.py`, so no model download happens in tests.

## Run this unit's tests (from the workspace root)

```bash
cd support-agent/backend && ../.venv/Scripts/python -m pytest -q tests/test_config_paths.py tests/test_mcp_startup.py tests/test_health_ready.py tests/test_api_structure.py tests/test_embedder_cache.py tests/test_init_db.py tests/test_skeleton_check.py
```

Coverage of this unit's changed code (a separate command, so a threshold exit stops nothing else):

```bash
cd support-agent/backend && ../.venv/Scripts/python -m pytest -q tests/test_config_paths.py tests/test_mcp_startup.py tests/test_health_ready.py tests/test_api_structure.py tests/test_embedder_cache.py tests/test_init_db.py tests/test_skeleton_check.py --cov=app.config --cov=app.services.mcp_manager --cov=app.api.health --cov=db.init_db --cov-report=term-missing
```

The skeleton check's evaluation code (`support-agent/scripts/skeleton_check.py`) is measured through `test_skeleton_check.py` by adding `--cov=../scripts` when needed.

## Expected coverage
- At least 80% line coverage on new and changed code (team.md). This floor is measured by Build and Test on the full suite; this unit's command reports the changed modules.
- Each test file covers the happy path and at least two error or edge cases.

## Mocking and stubbing
- MCP start-up: a temporary `servers.json` pointing at tiny fake stdio server scripts (one healthy, one that exits at once) in `tmp_path`. No real MCP servers are needed.
- Readiness: replace `db_connect` and the manager's status with stubs. A slow-database case uses a stub that sleeps longer than the probe timeout.
- Embedder: replace `fastembed.TextEmbedding` with a recording stub.
- Skeleton check: feed `evaluate()` scripted event lists shaped like the real SSE events (`tool_end` with `result.results[].source`, `check` with `approved`, `reply` with `stopped`). No network and no LLM.

## Test data
- `test_init_db.py` drops and recreates tables only inside `shop_test`, and restores a fully initialised state at the end, so the rest of the suite still finds its fixtures.
- No test touches the demo `shop` database.

## End to end (not unit-scoped)
`bash support-agent/scripts/verify.sh` is the intent's verification command. It runs at the unit checkpoint and needs Docker and the LLM key in `support-agent/.env`.
