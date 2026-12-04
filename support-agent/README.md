# Morrow Customer Support Agent

Decoupled **FastAPI + MCP + pgvector RAG** backend (`backend/`) and **React + TypeScript + Tailwind** frontend (`frontend/`).

## Repository layout

- `backend/` — FastAPI API (`app/`), sequential multi-agent runtime (`agent/`), 5 stdio MCP servers (`mcp_server/`), pgvector RAG (`rag/`, `knowledge/`), Postgres migrations (`db/`), and pytest suite (`tests/`).
- `frontend/` — Vite + React + TypeScript UI (`src/components/{layout,chat,inspector,modals}`, `src/hooks/`, `src/api/`).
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
Health probes: `http://127.0.0.1:8000/health/live` and `/health/ready`.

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

## Full-stack Docker & Cloud Deployment
See [docs/deployment.md](docs/deployment.md) for `docker compose up --build` and managed cloud deployment instructions.
