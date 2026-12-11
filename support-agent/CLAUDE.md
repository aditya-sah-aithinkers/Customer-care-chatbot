# Support Agent — Claude Code Control Guide

Read this file first. Do NOT scan `.venv/`, `node_modules/`, or `__pycache__/`.

## Repository layout
- `backend/` — Python 3.11 FastAPI API + sequential multi-agent runtime + MCP servers + pgvector RAG
  - `backend/app/` — HTTP layer (`main.py`, `config.py`, `dependencies.py`, `schemas.py`, `backend/app/api/`, `backend/app/services/`)
  - `backend/agent/` — Triage → PolicyAgent (with `ContextManager`) → Checker (`orchestrator.py`)
  - `backend/mcp_server/` — 5 stdio MCP servers (`orders`, `payments`, `shipping`, `tickets`, `knowledge`)
  - `backend/rag/` & `backend/knowledge/` — Markdown ingestion + pgvector hybrid search (`kb_chunks`)
  - `backend/db/` — PostgreSQL schema, seed, and migrations (`002`–`005`)
  - `backend/tests/` — Pytest suite
- `frontend/` — React 18 + TypeScript + Vite + Tailwind UI (`frontend/src/api/`, `frontend/src/hooks/`, `frontend/src/components/`, `frontend/src/pages/`)
- `infra/` & `docker-compose.yml` — Dockerfiles, nginx reverse proxy, pgvector DB
- `docs/` — `api-contract.md`, `design-system.md`, `deployment.md`, and `docs/ai-dlc/`

## Hard architectural boundaries
1. **Strict FE/BE separation:** No HTML/CSS/JS inside `backend/`. No SQL or business rules inside `frontend/`.
2. **Contract first:** Check `docs/api-contract.md` before changing any REST or SSE payload.
3. **File size discipline:** Keep route handlers, services, and React components focused (~50–180 lines).
4. **Context management:** Multi-turn history must pass through `backend/agent/context_manager.py` (`ContextManager.fit_messages`) so prompts never exceed the model's budget.
5. **RAG independence:** Queries read `kb_chunks` in PostgreSQL/pgvector, never `knowledge/*.md` at runtime.

## Commands (run focused checks to save tokens)
- Backend unit tests (no DB): `cd backend && ..\.venv\Scripts\python.exe -m pytest tests/test_context_manager.py tests/test_policy.py -v`
- Backend full suite (requires Postgres): `cd backend && ..\.venv\Scripts\python.exe -m pytest -q`
- Run backend dev server: `cd backend && ..\.venv\Scripts\uvicorn.exe app.main:app --reload`
- Frontend typecheck & build: `cd frontend && npm run typecheck && npm run build`
- Run frontend dev server: `cd frontend && npm run dev`

## Token-saving workflow for Claude Code
- Use `/clear` between unrelated tasks.
- Always use Plan Mode before multi-file edits; inspect only the files named in the task.
- Prefer running targeted test files over the entire suite until final verification.
