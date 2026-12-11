# Unit Test Instructions: u4-context-and-resilience

## Framework and setup
- pytest is configured in `support-agent/backend/pyproject.toml` and runs with the project virtualenv `support-agent/.venv`.
- Postgres with the `shop_test` database is needed for the session-rebuild and chat-route tests. The `_test` guard in `conftest.py` stays.
  - Start it with `docker compose -f support-agent/docker-compose.yml up -d --wait db`.
  - `DATABASE_URL_TEST` must be set in `support-agent/.env`.
- No test needs an LLM API key. Agent and route tests use the scripted LLM (`tests/scripted.py`).

## Run this unit's tests (from the workspace root)

```bash
cd support-agent/backend && ../.venv/Scripts/python -m pytest -q -p no:warnings tests/test_context_manager.py tests/test_context_bounds.py tests/test_session_rebuild.py tests/test_chat_sessions.py tests/test_swallowed_errors.py
```

Coverage of this unit's code is a separate command:

```bash
cd support-agent/backend && ../.venv/Scripts/python -m pytest -q -p no:warnings tests/test_context_manager.py tests/test_context_bounds.py tests/test_session_rebuild.py tests/test_chat_sessions.py tests/test_swallowed_errors.py --cov=agent --cov=app --cov-report=term-missing
```

## Expected coverage
- 80% line coverage on new and changed code (team.md, NFR1). It is measured by `diff-cover` in `bash support-agent/scripts/check.sh --full`. Build and Test checks it on the full suite.
- Each test file covers the happy path and at least two error or edge cases.

## Mocking and stubbing
- **Scripted LLM:** returns tool calls and replies in a fixed order, and records every payload it receives, so tests can check budgets and summaries.
- **Fake tools:** return fixed refund, store-credit and ticket results, including 20,000-character results for truncation.
- **`FakeClock`:** a function passed as `now`, for 24-hour expiry. There are no sleeps in tests.
- **Failing parts:** a `db_connect_fn` that raises (turn save, rebuild read), an observer that raises, and an MCP session whose `list_tools` raises.
- **Concurrency:** a slow loader built on `asyncio.Event` to show that rebuild happens once per id and that different ids run in parallel.
- **Log checks:** pytest `caplog` asserts the `component=... event=...` lines, and checks that no line holds a full session id.

## Test data
- `chat_turns` rows are inserted by `tests/session_helpers.py` with test session ids, and deleted by a fixture after each test.
- No test touches the demo `shop` database.

## Full check (not unit-scoped)
`COVERAGE_BASE=HEAD bash support-agent/scripts/check.sh --full`. The end-to-end verification command stays `bash support-agent/scripts/verify.sh`.
