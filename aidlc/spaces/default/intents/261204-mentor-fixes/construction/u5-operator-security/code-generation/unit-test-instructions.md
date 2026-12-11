# Unit Test Instructions: u5-operator-security

## Framework and setup
- pytest is configured in `support-agent/backend/pyproject.toml` and runs with the project virtualenv `support-agent/.venv`.
- Postgres with the `shop_test` database is needed only by the existing tests that now run with operator mode on, such as Reset and the DB viewer. Start it with `docker compose -f support-agent/docker-compose.yml up -d --wait db`.
- No test needs a real operator token or an LLM key. The fixtures use a fixed 40-character test token that is never a real secret.

## Run this unit's tests (from the workspace root)

```bash
cd support-agent/backend && ../.venv/Scripts/python -m pytest -q -p no:warnings tests/test_operator_config.py tests/test_operator_auth.py tests/test_route_inventory.py tests/test_nginx_config.py
```

Coverage of this unit's code is a separate command:

```bash
cd support-agent/backend && ../.venv/Scripts/python -m pytest -q -p no:warnings tests/test_operator_config.py tests/test_operator_auth.py tests/test_route_inventory.py tests/test_nginx_config.py --cov=app --cov-report=term-missing
```

The existing tests that call operator routes must still pass. Run the full backend suite as well: `cd support-agent/backend && ../.venv/Scripts/python -m pytest -q -p no:warnings`.

## Expected coverage
- 80% line coverage on new and changed code (team.md, NFR1). It is measured by `diff-cover` in `bash support-agent/scripts/check.sh --full`.
- Each test file covers the happy path and at least two error or edge cases.

## Mocking and stubbing
- **Operator settings:** set through `operator_on` and `operator_off` fixtures, which patch the environment and reload the settings. Tests never read the real `.env`.
- **Nothing runs on a refused request:** the Reset `run_command`, `db_connect` and `call_mcp_tool` are replaced with stubs that fail the test if they are called.
- **Log checks:** `caplog` asserts the `component=operator ...` lines and checks that no captured line holds the test token.
- **nginx:** the configs are parsed as text from `infra/`. The running-stack check is the `verify.sh` step.

## Test data
- No database rows are written by the new tests.

## Full check (not unit-scoped)
`COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full`. End-to-end: `bash support-agent/scripts/verify.sh`, which now includes the blocked-path step.
