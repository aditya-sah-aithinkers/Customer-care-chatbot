# Cloud Deployment Guide

## Architecture
- **Frontend (`frontend/`):** Static React/Vite bundle built by `infra/frontend.Dockerfile` (served via Nginx, CDN, Vercel, or Cloudflare Pages).
- **Backend (`backend/`):** FastAPI + 5 stdio MCP servers built by `infra/backend.Dockerfile` (runs on Cloud Run, AWS ECS Fargate, Railway, or Fly.io).
- **Database:** Managed PostgreSQL 16+ with the `pgvector` extension enabled (AWS RDS Postgres, Supabase, Neon, or Cloud SQL).

## Local full-stack Docker run
First copy `.env.example` to `.env` and set your LLM key (Compose requires `.env`). Then, from `support-agent/`:
```powershell
docker compose up --build
```
- Order: `db` becomes healthy, then the one-shot `init` service runs `python db/init_db.py`, then `backend` starts and becomes healthy, then `frontend` starts.
- `init` is first-run-only: on a database with a missing shop table it seeds and applies every migration; when `kb_chunks` is empty it loads the policy documents. On a filled database it changes nothing, so demo data survives `docker compose down` / `up`. If `init` fails, its log names the failed step (`component=init event=failed step=...`) and the backend does not start.
- First run on a clean volume takes a few minutes: seeding, migrations and the embedding-model download (about 130 MB). The model is kept on the `models` volume (`FASTEMBED_CACHE_PATH=/models`), shared by `init` and `backend`, so later starts reuse it.
- To start over with fresh demo data and a fresh model download: `docker compose down -v` (removes the `pgdata` and `models` volumes).
- Frontend: `http://localhost:3000` (proxies `/api` and `/health` to backend)
- Backend API: `http://localhost:8000` (`/health/live`, `/health/ready`)

### Health
- `/health/live` is 200 while the process runs.
- `/health/ready` is 200 only when the database answers and all five MCP servers (orders, payments, shipping, tickets, knowledge) are up. Otherwise it is 503 with `status: "not_ready"`, `database: "up" | "down"` and `missing` naming the servers that are not up. It answers within 2 s. There is no `degraded` state any more.
- The backend container's health check uses `/health/ready` (start period 180 s, every 10 s), so `docker compose up --wait` returns only when the stack is really usable.

### Verify the whole stack
```bash
bash scripts/verify.sh
```
Runs from any folder. It checks `.env`, Docker and Compose (v2.20 or newer), runs `docker compose up -d --build --wait` (printing init and backend start times), the backend tests inside the backend container against `shop_test`, the frontend typecheck and build, and `python scripts/skeleton_check.py`: one policy question that must come back grounded in `returns_and_refunds.md`, approved by the checker and stating the 30-day return window. It stops at the first failing step and names it. The skeleton check needs a working LLM key in `.env`; a provider error is reported as such.

## Cloud deployment steps (example: Cloud Run / ECS + Managed pgvector)
1. **Provision Postgres with pgvector:** Enable `CREATE EXTENSION IF NOT EXISTS vector;` and run `backend/db/seed.py` + `backend/db/apply_migrations.py` + `backend/rag/ingest.py` once from a migration job.
2. **Set secrets in your cloud secret manager:**
   - `DATABASE_URL` (pointing to managed pgvector DB with SSL)
   - `LLM_PROVIDER` (`gemini` or `groq` or `custom`) + `GEMINI_API_KEY` / `GROQ_API_KEY`
   - `CORS_ORIGINS` (exact origin of your deployed frontend, e.g. `https://support.example.com`)
3. **Deploy `infra/backend.Dockerfile`:** Set readiness probe to `GET /health/ready` (503 until the database and all five MCP servers are up) and liveness probe to `GET /health/live`. Ensure sticky sessions or use `chat_turns` Postgres persistence if scaling >1 replica.
4. **Deploy `frontend/`:** Build with `VITE_API_URL=https://api.example.com` (or proxy `/api` at your load balancer / Nginx).
