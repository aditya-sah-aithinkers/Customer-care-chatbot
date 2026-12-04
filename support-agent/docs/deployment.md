# Cloud Deployment Guide

## Architecture
- **Frontend (`frontend/`):** Static React/Vite bundle built by `infra/frontend.Dockerfile` (served via Nginx, CDN, Vercel, or Cloudflare Pages).
- **Backend (`backend/`):** FastAPI + 5 stdio MCP servers built by `infra/backend.Dockerfile` (runs on Cloud Run, AWS ECS Fargate, Railway, or Fly.io).
- **Database:** Managed PostgreSQL 16+ with the `pgvector` extension enabled (AWS RDS Postgres, Supabase, Neon, or Cloud SQL).

## Local full-stack Docker run
```powershell
docker compose up --build
```
- Frontend: `http://localhost:3000` (proxies `/api` and `/health` to backend)
- Backend API: `http://localhost:8000` (`/health/live`, `/health/ready`)

## Cloud deployment steps (example: Cloud Run / ECS + Managed pgvector)
1. **Provision Postgres with pgvector:** Enable `CREATE EXTENSION IF NOT EXISTS vector;` and run `backend/db/seed.py` + `backend/db/apply_migrations.py` + `backend/rag/ingest.py` once from a migration job.
2. **Set secrets in your cloud secret manager:**
   - `DATABASE_URL` (pointing to managed pgvector DB with SSL)
   - `LLM_PROVIDER` (`gemini` or `groq` or `custom`) + `GEMINI_API_KEY` / `GROQ_API_KEY`
   - `CORS_ORIGINS` (exact origin of your deployed frontend, e.g. `https://support.example.com`)
3. **Deploy `infra/backend.Dockerfile`:** Set readiness probe to `GET /health/ready` and liveness probe to `GET /health/live`. Ensure sticky sessions or use `chat_turns` Postgres persistence if scaling >1 replica.
4. **Deploy `frontend/`:** Build with `VITE_API_URL=https://api.example.com` (or proxy `/api` at your load balancer / Nginx).
