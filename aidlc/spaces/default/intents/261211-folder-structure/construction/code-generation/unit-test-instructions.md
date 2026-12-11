# Unit Test Instructions: folder structure refactor

## Framework

pytest from the existing backend setup (`support-agent/backend/pyproject.toml`), run with `support-agent/.venv`. Frontend behaviour is covered by the existing Vitest suite; no new frontend test is needed for file moves.

## Command for this work

Run from the workspace root:

```bash
support-agent/.venv/Scripts/python.exe -m pytest -c support-agent/backend/pyproject.toml support-agent/scripts/tests/test_layout.py -q
```

It needs no database. `scripts/tests/` exists after plan Step 3, and `test_layout.py` is written at Step 5, where it must fail first.

## What the tests check

- `.dockerignore` excludes `node_modules`, `.venv`, `.env`, `.agents`, `__pycache__`, `coverage` and `dist`.
- No file under `backend/` edits `sys.path`.
- `retriever`, `chunker`, `embedder` are in `backend/rag/` and not in `backend/mcp_server/`.
- `servers.json` starts five servers by module name, and each module exists.
- The frontend has `components/operator/`, no `components/modals/`, and `src/test/a11y.test.tsx`.

Cases cover the happy path plus the missing-file and old-location cases.

## Coverage

The 80% floor on changed lines is checked by the full local check at plan Step 13, not by this command.

## Test data and mocks

None. The tests only read files in the project.
