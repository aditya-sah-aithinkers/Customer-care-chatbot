# Component Inventory

Paths are relative to `support-agent/` unless noted.

## Components

### Backend HTTP API

- Location: `backend/app/`
- Does: FastAPI app, routes, operator guard, chat sessions, MCP process manager, serves `frontend/dist` when built.
- Depends on: Agent Runtime, MCP Tool Servers.

### Agent Runtime

- Location: `backend/agent/`
- Does: triage, policy agent, checker, context budget, LLM client, MCP client, CLI.
- Depends on: MCP Tool Servers (through `backend/servers.json`), an LLM provider.

### MCP Tool Servers

- Location: `backend/mcp_server/`, `backend/servers.json`
- Does: five stdio servers, business rules, refund service, mock gateway, database pool.
- Depends on: Postgres, RAG Pipeline.

### RAG Pipeline

- Location: `backend/rag/`, `backend/knowledge/`
- Does: chunk, embed, ingest, retrieve and evaluate the knowledge base.
- Depends on: `mcp_server.database`.

### Database Schema and Seed

- Location: `backend/db/`
- Does: `schema.sql`, migrations 002 to 005, seed data, one-shot initialisation.
- Depends on: Postgres, RAG Pipeline.

### Backend Test Suite

- Location: `backend/tests/`
- Does: tests for agents, API, MCP tools and RAG.
- Depends on: all backend folders, Postgres.

### React Chat Frontend

- Location: `frontend/`
- Does: chat page, inspector, operator sign-in, database and reset dialogs.
- Depends on: Backend HTTP API.

### Container and Proxy Infrastructure

- Location: `infra/`, `docker-compose.yml`, `docker-compose.operator.yml`, `.dockerignore`
- Does: images, nginx, local stack.
- Depends on: backend and frontend folder layout.

### CI Pipeline

- Location: `.github/workflows/ci.yml`, `.githooks/` (repository root)
- Does: runs the check script on push to `main` and before commit and push.
- Depends on: Developer Scripts and Quality Checks.

### Developer Scripts and Quality Checks

- Location: `scripts/`, including `scripts/tests/`
- Does: `check.sh`, `task.sh`, `verify.sh`, structure, size, lock, docs and context checks, and their tests.
- Depends on: the folder layout of the app and repository.

### Project Documentation and Agent Rules

- Location: `docs/`, `AGENTS.md`, `CLAUDE.md`, `.claude/rules/`, `skills-lock.json`, `README.md` (repository root)
- Does: guides, API contract, open work, mentor issue checklist, rules for coding agents.
- Depends on: file paths staying correct.
