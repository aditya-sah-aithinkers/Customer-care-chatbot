# Test Results: folder structure refactor

Run on 2026-12-11 against the working tree on top of local commit `b54cc0d`. Instructions: `build-instructions.md`, `../code-generation/unit-test-instructions.md`; plan: `../code-generation/code-generation-plan.md`; earlier results: `../code-generation/code-summary.md`.

## Build

Success. `docker compose up -d --build --wait` rebuilt and started backend and frontend; the database container and its data were kept.

## Results

| Command | Result |
|---|---|
| `bash support-agent/scripts/check.sh --full` | Exit 0, all steps passed |
| Backend and tooling tests (in that check) | 468 passed, 0 failed, 0 skipped |
| Frontend tests | 86 passed in 9 files |
| `python -m pytest -c support-agent/backend/pyproject.toml support-agent/scripts/tests/test_layout.py -q` | 9 passed |
| `GET /health/ready` | 200, database and all five MCP servers up |
| Frontend `GET http://localhost:3000/` | 200 |
| `python scripts/skeleton_check.py` | Passed: 30-day return window, cited from the returns policy |

One warning in the backend tests: a `psycopg_pool` deprecation notice. No failures.

## Coverage

- Changed lines: 100% (54 lines, 0 missing; minimum 80%).
- Frontend lines: 84.23%, the same as before the change.

## Target Verification Matrix

See `build-and-test-summary.md`. All applicable targets are Met.

## Not run

`scripts/verify.sh` as one script, an operator reset on the live database, and GitHub Actions (nothing is pushed). No browser test in a real browser; the frontend tests run in jsdom.
