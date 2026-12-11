# Build Instructions: folder structure refactor

Inputs: `code-generation-plan.md`, `unit-test-instructions.md` and `code-summary.md` in `../code-generation/`. Commands run from `support-agent/` unless stated.

## Dependencies

- Once per clone: `bash scripts/task.sh setup` (git hooks, Python dev packages into `.venv`, `npm ci` in `frontend/`).
- Docker Desktop for the database and the full app.

## Environment

- `.env` in `support-agent/` (copy `.env.example`) with the model API key. Never commit it.

## Build

- Whole app: `docker compose up -d --build --wait`
- Frontend only: `npm run build` in `frontend/`
- Backend: nothing to compile. Modules run with `python -m` from `backend/`, for example `python -m rag.ingest`.

## Verify

- `bash scripts/check.sh --full` (lint, format, types, tests, build, coverage)
- `curl http://localhost:8000/health/ready` returns `"ready": true` with five servers up
- `python scripts/skeleton_check.py` asks one chat question and checks for a grounded answer

## Troubleshooting

- `ModuleNotFoundError` when running a backend file by path: use the `python -m` form from `backend/`.
- Database errors in tests: `docker compose up -d --wait db`.
