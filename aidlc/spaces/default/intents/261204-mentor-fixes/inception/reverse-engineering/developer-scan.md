# Developer Code Scan: FDE_new (unrecorded project-root repo)

- Breadth: full rescan (NO_STORE), depth Standard, snapshot paths `./`
- Date: 2026-12-04; commit: unknown (the workspace is not a git repository)
- Method: static reading only. No tests, builds, servers or scripts of the project were run. Every finding marked "static" below must be confirmed by running the code.

## Developer Code Scan Results

### Scan Coverage
- **Analyzed deeply**:
  - support-agent/backend/app/ (main.py, config.py, dependencies.py, schemas.py, api/*.py, services/*.py)
  - support-agent/backend/agent/ (all 12 files)
  - support-agent/backend/mcp_server/ (all 13 files)
  - support-agent/backend/rag/ingest.py, support-agent/backend/rag/eval_retrieval.py
  - support-agent/backend/db/schema.sql, support-agent/backend/db/apply_migrations.py, support-agent/backend/db/migrations/ (002-005)
  - support-agent/backend/servers.json, support-agent/backend/pyproject.toml, support-agent/backend/requirements.txt
  - support-agent/backend/tests/conftest.py, scripted.py, test_rag.py, test_api_structure.py, test_context_manager.py, test_ui_database.py, test_policy.py
  - support-agent/frontend/ (all of src/, package.json, vite/tsconfig/tailwind/postcss config, index.html)
  - support-agent/infra/ (backend.Dockerfile, frontend.Dockerfile, nginx.conf), support-agent/docker-compose.yml
  - support-agent/.github/workflows/ci.yml
  - support-agent/README.md, SETUP.md, RAG_SETUP.md, AGENT_SETUP.md, AGENTS.md, CLAUDE.md, .claude/rules/*.md, .gitignore, .claudeignore, .env.example, skills-lock.json
  - support-agent/docs/ (api-contract.md, deployment.md, design-system.md, ai-dlc/*.md)
  - skills-lock.json (workspace root)
- **Skimmed only**:
  - support-agent/backend/db/seed.py (structure, edge-case order list and `seed()` signature; random-data generation not read line by line)
  - support-agent/backend/tests/test_agent.py, test_multi_agent.py, test_fast_paths.py, test_tools.py, test_concurrency.py (imports and test names only)
  - support-agent/backend/knowledge/ (returns_and_refunds.md read; the other six policy documents listed by name and size)
  - support-agent/backend/rag/eval_questions.json (not opened; its role is known from eval_retrieval.py and test_rag.py)
- **Left out** (not opened):
  - support-agent/.venv/ (virtualenv, gitignored)
  - support-agent/.pytest_cache/, support-agent/backend/.pytest_cache/ (tool cache)
  - `__pycache__/` folders (gitignored)
  - support-agent/.env (gitignored secrets file; only `.env.example` was read)
  - support-agent/shop.db (gitignored binary SQLite leftover; no code references it)
  - support-agent/.agents/ (vendored third-party skill `design-taste-frontend`, pinned in support-agent/skills-lock.json; excluded by .claudeignore)
  - .agents/ at the workspace root (vendored third-party Vercel skills pinned in the root skills-lock.json)
  - AI-DLC's own install: .claude/, aidlc/, and the root .gitignore (wholly the AI-DLC marked block)
  - No node_modules/, dist/ or vector-store data folders exist on disk (pgvector data lives in the Docker volume `pgdata`, outside the tree)

### Packages Found
- support-agent/backend — application (FastAPI service + CLI) — Python 3.11 — HTTP API, multi-agent runtime, 5 MCP servers, RAG, DB scripts, tests
  - app/ — HTTP layer (routers `health`, `chat`, `db_viewer`, `tools`, `admin`; services `mcp_manager`, `session_store`, `context_manager` re-export)
  - agent/ — Triage -> PolicyAgent -> Checker orchestrator, LLM wrapper, MCP client adapter, ContextManager, terminal chat CLI, LLM self-check CLI
  - mcp_server/ — 5 stdio FastMCP servers (`orders`, `payments`, `shipping`, `tickets`, `knowledge`) + shared modules (`common`, `db`, `policy`, `refund_service`, `mock_gateway`, `retriever`, `embedder`, `chunker`)
  - rag/ — ingestion and retrieval evaluation scripts
  - knowledge/ — 7 Markdown policy documents (RAG source)
  - db/ — schema, deterministic seed, migrations 002-005
  - tests/ — pytest suite (12 files, 10 test modules, about 1,740 lines)
- support-agent/frontend — single-page app — TypeScript/React 18 — customer chat UI with inspector drawer, DB viewer and reset modals
- support-agent/infra — container build files — Dockerfile/nginx — backend image, frontend image (nginx static + reverse proxy)

### Build System
- **Type**: Backend: pip + setuptools (`pyproject.toml` declares the project and pytest options only; dependencies live in `requirements.txt`). Frontend: npm + Vite 6 + TypeScript 5 (`tsc -b && vite build`). Containers: Docker Compose.
- **Config Files**: support-agent/backend/pyproject.toml, support-agent/backend/requirements.txt, support-agent/frontend/package.json, tsconfig.json, tsconfig.app.json, tsconfig.node.json, vite.config.ts, tailwind.config.js, postcss.config.js, support-agent/docker-compose.yml, support-agent/infra/*.Dockerfile, support-agent/infra/nginx.conf, support-agent/backend/servers.json
- **Build Dependencies**: frontend -> backend only over HTTP/SSE (`/api/*`, `/health/*`, Vite proxy in dev, nginx proxy in Docker). app -> agent (imports `agent.llm`, `agent.mcp_tools`, `agent.orchestrator`). agent -> mcp_server only at runtime through MCP stdio sessions (no Python import). rag -> mcp_server (path-inserts `mcp_server/` and imports `chunker`, `db`, `embedder`, `retriever`). app/api/admin -> db/seed.py, db/apply_migrations.py, rag/ingest.py as subprocesses.

### APIs Discovered
- REST + SSE (FastAPI) — support-agent/backend/app/api/ — 21 endpoints: health 2, chat 4 (incl. SSE `/api/chat/stream`), db viewer 2, tools/console 9, admin 4 (reset, race, gateway-demo, scenarios/run)
- MCP tools (stdio, FastMCP) — support-agent/backend/mcp_server/*_server.py — 17 tools: orders 4, payments 4, shipping 3, tickets 4, knowledge 2
- Outbound LLM API — support-agent/backend/agent/llm.py — OpenAI-compatible `chat.completions.create` against Gemini, Groq, Ollama or a custom base URL
- CLI entry points — agent/chat.py, agent/check_llm.py, db/seed.py, db/apply_migrations.py, rag/ingest.py, rag/eval_retrieval.py

### Frameworks & Libraries
- fastapi — unpinned — HTTP API, StreamingResponse for SSE
- uvicorn — unpinned — ASGI server
- mcp[cli] — `<2` — MCP client (`ClientSession`, `stdio_client`) and server (`FastMCP`)
- psycopg[binary,pool] — unpinned (v3 API) — PostgreSQL access and connection pool
- openai — unpinned — OpenAI-compatible LLM client
- fastembed — unpinned — local embedding model `BAAI/bge-small-en-v1.5` (384 dims)
- python-dotenv, faker, pytest — unpinned — env loading, seed data, tests
- httpx — not declared (transitive via openai); imported directly in mcp_manager.py and tests
- PostgreSQL 16 + pgvector — `pgvector/pgvector:pg16` image — relational store and vector search (HNSW + GIN tsvector)
- react / react-dom — ^18.3.1 — UI
- lucide-react — ^0.468.0 — icons
- vite ^6.0.5, @vitejs/plugin-react ^4.3.4, typescript ^5.7.2, tailwindcss ^3.4.17, postcss ^8.4.49, autoprefixer ^10.4.20 — frontend toolchain
- nginx 1.27-alpine, node 22-alpine, python 3.11-slim — container bases

### Test Coverage
- **Test Directories**: support-agent/backend/tests/ (no frontend tests exist)
- **Test Frameworks**: pytest (+ FastAPI TestClient); scripted fake LLM in tests/scripted.py; offline `hash` embedder forced in conftest.py
- **Coverage Config**: absent (no pytest-cov, no coverage settings). Most tests need a live Postgres `shop_test` database with pgvector; only test_context_manager.py, test_policy.py, test_api_structure.py and parts of test_agent/test_fast_paths run without it.

### Code Quality Indicators
- **Linting**: none configured (no ruff/flake8/black config in pyproject.toml, no ESLint/Prettier config in frontend). `# noqa: E402` markers show someone ran flake8-style checks ad hoc.
- **CI/CD**: support-agent/.github/workflows/ci.yml — backend job (pgvector service, `pytest -q`) and frontend job (`npm install && npm run typecheck && npm run build`). No deploy stage. It only runs if support-agent/ is the root of a GitHub repository; this workspace is not a git repository.
- **Documentation**: README.md (current), docs/api-contract.md, docs/deployment.md, docs/design-system.md, docs/ai-dlc/{intent,architecture,work-plan}.md, CLAUDE.md, AGENTS.md, .claude/rules/*. SETUP.md, RAG_SETUP.md and AGENT_SETUP.md are stale (they still reference `uvicorn ui.app:app`, a root `requirements.txt`, and running scripts from support-agent/). Python modules carry good explanatory docstrings.

### Technical Debt Signals
- **Path root bug (static, high impact)**: support-agent/backend/app/config.py:8 sets `BACKEND_ROOT = Path(__file__).resolve().parents[2]`, which is `support-agent/` locally and `/` inside the Docker image, not `backend/`. Consequences: mcp_manager.py:27 reads `<BACKEND_ROOT>/servers.json` (does not exist there), so no MCP server starts in the web app; admin.py:25 runs `db/seed.py`, `db/apply_migrations.py`, `rag/ingest.py` with `cwd=BACKEND_ROOT` (files not found, so `/api/reset` fails); main.py:49 mounts `REPO_ROOT/frontend/dist` from the wrong folder. The terminal CLI (agent/mcp_tools.py uses `parents[1]`) is unaffected. Must be confirmed by running.
- **Silent degradation**: when servers.json cannot be read the exception escapes `_start_servers` outside the per-server try (mcp_manager.py:27-48); `start()` still returns, `server_status` stays empty, `/health/ready` then reports `ready` (health.py:22 only counts servers marked down), and the policy agent runs with zero tools, so even the automatic escalation fails and replies "please contact our support team directly".
- **Swallowed errors**: session_store.py:53 `except Exception: pass`; orchestrator.py:85 and policy_agent.py:84 swallow observer errors; tools.py:28 hides list_tools failures.
- **Unauthenticated admin surface**: `/api/reset`, `/api/call` (any tool with any `customer_email`), `/api/gateway`, `/api/race`, `/api/gateway-demo`, `/api/scenarios/run` have no auth and are proxied by nginx `/api/` in the Docker deployment. The customer-facing TopBar shows Database and Reset buttons.
- **Contract mismatch**: frontend `KnowledgePassage` (types/api.ts:44) expects `content` and `score`; `search_policy` returns `text` and `similarity` (retriever.py:66-73), so the Knowledge tab shows headings with empty bodies and no score.
- **Frontend typecheck gaps (static)**: root tsconfig.json has `"files": []` with references, so `npm run typecheck` (`tsc --noEmit`) checks no files; there is no `vite-env.d.ts`, so `import.meta.env.VITE_API_URL` (client.ts:9) is likely a type error under `tsc -b` in `npm run build`. No package-lock.json, so `npm install` in CI and Docker is not reproducible.
- **Context management limits**: PolicyAgent.messages (policy_agent.py:68,136,168) grows without bound in memory; only the payload sent to the model is fitted. The rolling summary only recognises `E\d{4,}` order IDs (context_manager.py:16) and keeps no amounts or outcomes. `fit_messages` can keep one unit larger than the budget. Sessions are in-process memory (session_store.py), lost on restart and not shared across replicas; `chat_turns` rows are written but never read back.
- **RAG removal path**: ingest.py:42-44 deletes `kb_chunks` rows whose source file is gone, and `/api/reset` runs ingest, so removing knowledge/*.md then pressing Reset empties the knowledge base. test_rag.py:155 `test_retrieval_works_after_source_files_removed` monkeypatches `ingest.KNOWLEDGE_DIR` but never calls ingest and never removes the real files, so it proves only that search reads the database.
- **Duplicated logic**: MCP server start-up exists twice (mcp_manager.py `_start_servers` and mcp_tools.py `__aenter__`); `.env` loading is repeated in five modules; `MAX_CONTEXT_CHARS`/`KEEP_RECENT_MESSAGES` are read in config.py and again in policy_agent.py; demo customers hard-coded in config.py.
- **Private-member coupling**: orchestrator.py:167-172 sets `self.agent._on_event` and calls `self.agent._hand_over`.
- **Unpinned dependencies** in requirements.txt; `httpx` used but not declared.
- **Docker Compose does not initialise the database**: no seed/migrate/ingest job, so a fresh `docker compose up --build` has an empty schema.
- **Larger files**: seed.py 330 lines, db_viewer.py 269, admin.py 263 (scenario runner with long literal tables), llm.py 261, checker.py 227. No file exceeds 350 lines; every frontend file is 125 lines or fewer.
- **Stale cue in seed.py:212** ("NOTE: add a returnable check") although the returnable check exists in policy.py:77.
- **Hard-coded defaults**: `postgresql://support:support@localhost:5432/shop` fallback in four modules; demo credentials in docker-compose.yml and ci.yml (demo-only values).

## Handoff Summary
- **Intent-relevant finding**: Most structural mentor points are already addressed in this snapshot: FE and BE are separate (`support-agent/backend/`, `support-agent/frontend/`), the UI is React + TypeScript with a component hierarchy (`src/{pages,components/{layout,chat,inspector,modals},hooks,api,types}`), no file exceeds 350 lines, a ContextManager exists (backend/agent/context_manager.py), the first screen is chat-first with the inspector collapsed (SupportChatPage.tsx:17), and docs/deployment.md plus Dockerfiles exist. The chat UI is `support-agent/frontend/src/pages/SupportChatPage.tsx` (web) and `support-agent/backend/agent/chat.py` (terminal). The mentor points that remain open are runtime correctness and depth: the `BACKEND_ROOT` path bug (app/config.py:8) very likely stops MCP servers and Reset in the web app; readiness reports `ready` with zero tools; admin endpoints are unauthenticated; the RAG-independence test does not exercise file removal plus re-ingest; the frontend typecheck checks nothing; deployment has no cloud IaC, no DB initialisation job and no pinned dependencies; three setup docs are stale.
- **Risks / follow-up**: (1) All "static" findings above were not executed; the next stage must run the backend (uvicorn from backend/), `npm run build`, and the pytest suite against pgvector before relying on them. (2) The workspace is not a git repository and the code sits one level down in `support-agent/`; CI only works if `support-agent/` becomes the repo root. (3) `.env` exists locally and was not opened; it must stay out of version control (it is gitignored). (4) The vendored `design-taste-frontend` skill is flagged in AGENTS.md as having a critical security-scan finding; do not run its scripts.
