# Component Inventory

Each heading below is a component name used verbatim in the Scope of Analysis block of reverse-engineering-timestamp.md.

### Backend HTTP API

- **Path**: support-agent/backend/app/
- **Responsibility**: FastAPI app wiring (lifespan, CORS, routers, optional static mount), configuration from environment, shared singletons, request schemas, 21 REST/SSE endpoints across `health`, `chat`, `db_viewer`, `tools`, `admin` routers, MCP process manager, in-memory chat session store.
- **Depends on**: Agent Runtime (imports `agent.llm`, `agent.mcp_tools`, `agent.orchestrator`), MCP Tool Servers (spawned as subprocesses), Database Schema and Seed (direct SQL), RAG Pipeline (`rag/ingest.py` subprocess on reset).
- **Used by**: React Chat Frontend, Container and Proxy Infrastructure.
- **Key files**: main.py, config.py, dependencies.py, schemas.py, api/chat.py, api/admin.py, api/db_viewer.py, api/tools.py, api/health.py, services/mcp_manager.py, services/session_store.py.

### Agent Runtime

- **Path**: support-agent/backend/agent/
- **Responsibility**: Sequential multi-agent pipeline. `SupportOrchestrator` runs `Triage` (rules then model), `PolicyAgent` (LLM tool loop, max 8 steps, automatic hand-over), and `Checker` (code checks + quoted model review, one revision). `ContextManager` budgets messages and keeps a rolling summary. `LLM` wraps OpenAI-compatible providers with pacing, retries and fallbacks. `McpTools` adapts MCP tools to OpenAI tool schemas and injects identity and idempotency keys. Prompts for all three agents. Terminal chat and LLM self-check CLIs.
- **Depends on**: MCP Tool Servers (runtime MCP sessions), external LLM endpoint.
- **Used by**: Backend HTTP API, Backend Test Suite.

### MCP Tool Servers

- **Path**: support-agent/backend/mcp_server/
- **Responsibility**: Five FastMCP stdio servers exposing 17 tools (orders 4, payments 4, shipping 3, tickets 4, knowledge 2). Shared helpers: transaction-plus-audit wrapper (`common.run_tool`), connection pool (`db.py`), business rules (`policy.py`), two-phase refunds (`refund_service.py`), mock payment gateway (`mock_gateway.py`), hybrid retriever (`retriever.py`), embedder (`embedder.py`), Markdown chunker (`chunker.py`).
- **Depends on**: Database Schema and Seed (tables), PostgreSQL + pgvector, fastembed model (knowledge server).
- **Used by**: Agent Runtime, Backend HTTP API (console endpoints), RAG Pipeline (imports chunker/db/embedder/retriever), Backend Test Suite.

### RAG Pipeline

- **Path**: support-agent/backend/rag/ and support-agent/backend/knowledge/
- **Responsibility**: Ingest 7 Markdown policy documents into `kb_chunks` (heading-based chunks up to 1,100 chars, content hashes to skip unchanged files, deletion of chunks whose source file no longer exists); evaluate retrieval (hit@1, hit@k, MRR, out-of-scope confidence, threshold suggestion).
- **Depends on**: MCP Tool Servers modules (`chunker`, `db`, `embedder`, `retriever`), migration 003 (`kb_chunks`, pgvector).
- **Used by**: Backend HTTP API (`/api/reset`), Backend Test Suite, operators from the CLI.

### Database Schema and Seed

- **Path**: support-agent/backend/db/
- **Responsibility**: Base schema (customers, products, orders, order_items, payments, shipments, refunds, escalations, audit_log), deterministic Faker seed with 200 random customers, 500 random orders and 14 fixed edge-case orders E1001-E1014 for six demo customers, migrations 002 (refund status, store credit, gateway, lost reports, ticket notes, outbox), 003 (pgvector `kb_chunks`), 004 (`demo_meta` reset marker), 005 (`chat_turns`), and a migration runner that re-applies every file each time.
- **Depends on**: PostgreSQL 16 + pgvector.
- **Used by**: MCP Tool Servers, Backend HTTP API, RAG Pipeline, Backend Test Suite.

### Backend Test Suite

- **Path**: support-agent/backend/tests/
- **Responsibility**: pytest suite (12 files, 10 test modules, about 1,740 lines): tool rules and concurrency, RAG chunking/ingest/retrieval, agent loop with a scripted LLM, multi-agent pipeline and checker modes, fast paths, ContextManager, API route registration, DB viewer. Uses a `*_test` database guard and the offline hash embedder.
- **Depends on**: Agent Runtime, MCP Tool Servers, RAG Pipeline, Database Schema and Seed, Backend HTTP API; a live Postgres `shop_test` for most tests.
- **Used by**: CI Pipeline.

### React Chat Frontend

- **Path**: support-agent/frontend/
- **Responsibility**: The web chat UI. `SupportChatPage` composes `TopBar`, `ChatPane` (`CustomerSwitcher`, `MessageList`, `SuggestionChips`, `Composer`), a collapsed-by-default `InspectorDrawer` (`FlowDiagram`, `TimelineTab`, `KnowledgeTab`, `AccountTab`), `DatabaseModal` and `ResetModal`. Hooks `useChatStream` (session, SSE event handling), `useCustomers`, `useSystemStatus`. `api/client.ts` holds all fetch and SSE parsing; `types/api.ts` mirrors the contract.
- **Depends on**: Backend HTTP API (REST + SSE).
- **Used by**: end users through the browser; Container and Proxy Infrastructure (built into the nginx image).

### Container and Proxy Infrastructure

- **Path**: support-agent/infra/ and support-agent/docker-compose.yml
- **Responsibility**: `db` service (pgvector/pgvector:pg16, named volume), backend image (python:3.11-slim, uvicorn, HEALTHCHECK on /health/live), frontend image (node build stage, nginx serving `dist/` and proxying `/api/` and `/health/` to `backend:8000` with buffering off for SSE).
- **Depends on**: Backend HTTP API, React Chat Frontend, `.env` file.
- **Used by**: local full-stack runs; the cloud path described in docs/deployment.md.

### CI Pipeline

- **Path**: support-agent/.github/workflows/ci.yml
- **Responsibility**: On push to main and pull requests: backend job with a pgvector service runs `pytest -q`; frontend job runs `npm install`, `npm run typecheck`, `npm run build`. No lint, coverage, image build or deploy stage.
- **Depends on**: Backend Test Suite, React Chat Frontend; requires `support-agent/` to be the git repository root.
- **Used by**: none in this workspace (it is not a git repository).

### Project Documentation and Agent Rules

- **Path**: support-agent/*.md, support-agent/docs/, support-agent/.claude/rules/, support-agent/CLAUDE.md, support-agent/AGENTS.md
- **Responsibility**: README quick start, API and SSE contract, deployment guide, design-system spec, intent/architecture/work-plan, setup guides (three of which are stale), rules for coding agents (FE/BE separation, file-size discipline, context management, RAG independence, identity injection).
- **Depends on**: nothing at runtime.
- **Used by**: developers and coding agents.

## Dependency Matrix

| Component | HTTP API | Agent | MCP | RAG | DB | Tests | Frontend | Infra | CI |
|---|---|---|---|---|---|---|---|---|---|
| Backend HTTP API | - | uses | spawns/calls | runs ingest | SQL | - | - | - | - |
| Agent Runtime | - | - | MCP sessions | - | - | - | - | - | - |
| MCP Tool Servers | - | - | - | - | SQL | - | - | - | - |
| RAG Pipeline | - | - | imports modules | - | SQL | - | - | - | - |
| React Chat Frontend | REST/SSE | - | - | - | - | - | - | - | - |
| Container and Proxy Infrastructure | builds | - | - | - | runs db | - | builds | - | - |
| Backend Test Suite | tests | tests | tests | tests | seeds | - | - | - | - |
| CI Pipeline | - | - | - | - | - | runs | builds | - | - |
