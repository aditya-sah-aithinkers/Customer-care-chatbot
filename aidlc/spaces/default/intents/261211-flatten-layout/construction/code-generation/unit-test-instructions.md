# Unit test instructions

## Framework

pytest, already configured in `backend/pyproject.toml`; it collects the tooling tests in `scripts/tests/`. No new dependency.

## Command for this work

From the workspace root, after the move:

```bash
cd backend && ../.venv/Scripts/python -m pytest -q -rs ../scripts/tests
```

On Linux the interpreter is `../.venv/bin/python`.

Before the move (Steps 2 to 4), the same tests run as:

```bash
cd support-agent/backend && ../.venv/Scripts/python -m pytest -q -rs ../scripts/tests
```

Between the move and the new `.venv` (Steps 7 to 12), the old interpreter is used:

```bash
cd backend && ../support-agent/.venv/Scripts/python -m pytest -q -rs ../scripts/tests
```

## Tests

- One check per requirement, mostly in `test_layout.py` and the existing check, hook and CI tests.
- Each changed check keeps its happy path and at least two error cases.
- `-rs` prints skip reasons. A module that skips in this checkout is a failure of this work.

## Coverage

At least 80% of changed lines, judged by `bash scripts/check.sh --full` on the whole suite, not by this command.

## Mocking and data

Tooling tests read project files or build throwaway folders under pytest's `tmp_path`. They need no database, Docker or network.
