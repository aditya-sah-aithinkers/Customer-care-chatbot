# Morrow Customer Support Agent

Decoupled **FastAPI + MCP + pgvector RAG** backend (`backend/`) and **React + TypeScript + Tailwind** frontend (`frontend/`).

## Repository layout

- `backend/` — FastAPI API (`backend/app/`), sequential multi-agent runtime (`backend/agent/`), 5 stdio MCP servers (`backend/mcp_server/`), pgvector RAG (`backend/rag/`, `backend/knowledge/`), Postgres migrations (`backend/db/`), and pytest suite (`backend/tests/`).
- `frontend/` — Vite + React + TypeScript UI (`src/components/{layout,chat,inspector,modals}`, `frontend/src/hooks/`, `frontend/src/api/`).
- `docs/` — [API & SSE Contract](docs/api-contract.md), [Design System](docs/design-system.md), [Deployment Guide](docs/deployment.md), and `docs/ai-dlc/`.
- `infra/` & `docker-compose.yml` — Containerized PostgreSQL (`pgvector`), backend API, and Nginx frontend.
- `CLAUDE.md` & `.claude/rules/` — Context-controlled instructions for Claude Code.

## Quick start (local development)

### 1. Start Postgres (`pgvector`) & initialize data
```powershell
docker compose up -d db
docker compose exec -T db createdb -U support shop_test
```

From `support-agent/`:
```powershell
.\.venv\Scripts\Activate.ps1
cd backend
python db/seed.py
python db/apply_migrations.py
python rag/ingest.py
```

### 2. Run the backend API
```powershell
cd backend
..\.venv\Scripts\uvicorn.exe app.main:app --reload
```
Health probes: `http://127.0.0.1:8000/health/live` (process running) and `/health/ready` (200 only when the database and all five MCP servers are up; otherwise 503 with `status: "not_ready"` and `missing` naming the servers that are down).

### 3. Run the React + TypeScript frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Vite proxies `/api/*` and `/health/*` to `http://127.0.0.1:8000`.

## Validation

```powershell
# Backend (from backend/)
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe rag/eval_retrieval.py --verbose

# Frontend (from frontend/)
npm run typecheck
npm run build
```

## Checks and tasks

One task runner works in Git Bash on Windows and on Linux (from `support-agent/`):

```bash
bash scripts/task.sh setup    # once per clone: git hooks on, npm ci, hashed Python dev install
bash scripts/task.sh dev      # backend (uvicorn --reload) + frontend (vite) dev servers
bash scripts/task.sh test     # backend pytest (needs Postgres) + frontend Vitest
bash scripts/task.sh check    # the full local check, the same one CI runs
bash scripts/task.sh reset    # restore the demo shop data, load new or changed policy documents
bash scripts/task.sh kb-sync  # sync the knowledge base with backend/knowledge/ (removes deleted files)
```

`kb-sync` runs `python rag/ingest.py --sync` from `backend/` and is the only command that
removes chunks of policy files you deleted; plain `python rag/ingest.py`, first start and
`POST /api/reset` never remove anything. It prints a report (added, re-indexed, unchanged,
removed, skipped files, chunks now). Flags: `--allow-empty` lets a sync that finds no
readable policy file empty the knowledge base (otherwise it is refused);
`--rebuild` re-embeds every file. An unreadable (not UTF-8) or empty file is skipped and
keeps its chunks. Exit codes: 0 done, 1 refused or a file skipped, 2 usage error, 3 the sync
failed and nothing was changed.

Run `setup` once in every new clone: it switches on the tracked git hooks in `../.githooks/`.
The `pre-commit` hook runs `scripts/check.sh --full` when you commit on `main` (the
squash-merge) and `--fast` on any other branch; `pre-push` always runs `--full`. A failing
step refuses the commit or push and is named. The full check runs the lock-file and
structure checks (`scripts/checks/`), Ruff, ESLint, Prettier, the typecheck, the backend
tests against `shop_test` with coverage, the frontend build and tests with coverage, and
changed-line coverage of at least `DIFF_COVERAGE_MIN` in `scripts/checks/gates.conf`.
GitHub Actions (`../.github/workflows/ci.yml`) re-runs it after every push to `main`.

## Full-stack Docker & Cloud Deployment
Copy `.env.example` to `.env` and set your LLM key, then from `support-agent/`:
```bash
docker compose up --build     # db -> one-shot init (first run only) -> backend healthy -> frontend
bash scripts/verify.sh        # whole-stack check, ends with a scripted chat question
```
The first run seeds the database, loads the policy documents and downloads the embedding model (kept on the `models` volume), so it takes a few minutes; later runs reuse both. `docker compose down -v` starts over. See [docs/deployment.md](docs/deployment.md) for details and managed cloud deployment instructions.

## Operator mode
Reset, the MCP tool console, the gateway controls, the race and scenario demos, the database viewer and the inspector lists are **operator endpoints** (full list in [docs/api-contract.md](docs/api-contract.md#operator-mode)). Customer chat never needs them.

- **Off (default).** With `OPERATOR_MODE` unset or `off`, every operator endpoint answers 404 and the API docs (`/docs`) are off. The public nginx config (`infra/nginx.conf`, used by `docker compose up`) also answers 404 for them itself.
- **On, for local operator use.** Put a token of at least 32 characters in `.env` (`OPERATOR_TOKEN=...`; make one with `python -c "import secrets; print(secrets.token_urlsafe(32))"`), then start the stack with the operator override, which sets `OPERATOR_MODE=on` and forwards the operator paths through `infra/nginx.local.conf`:
  ```bash
  docker compose -f docker-compose.yml -f docker-compose.operator.yml up --build
  ```
  Each operator request then needs `Authorization: Bearer <OPERATOR_TOKEN>`, for example `curl -X POST -H "Authorization: Bearer $OPERATOR_TOKEN" http://localhost:8000/api/reset`. Without a valid token the answer is 401. The backend refuses to start with operator mode on and a missing or short token. Never use the override on a public deployment.
- For the local dev servers (`uvicorn` + Vite), set `OPERATOR_MODE=on` and `OPERATOR_TOKEN` in `.env` the same way.
- `GET /api/operator/status` (public) says whether operator mode is on, and whether a sent token is valid.

**The web UI until the chat-UI update (u6):** with operator mode off, the Database, Reset, MCP console and inspector panels get 404s; customer chat works as before. With operator mode on, the current UI does not send the token yet, so those panels get 401. Use `curl` with the token as above until the UI asks for it.
