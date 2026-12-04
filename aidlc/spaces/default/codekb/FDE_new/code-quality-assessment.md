# Code Quality Assessment

Method: static reading of every source file under `support-agent/` (see reverse-engineering-timestamp.md for coverage). Nothing was executed. Findings tagged **(static)** are inferred from code and must be confirmed by running the system before they are treated as facts.

## Summary

The backend domain core (MCP tools, business rules, two-phase refunds, checker) is careful, well tested and well commented. The project has already been restructured in response to most of the mentor's structural points. The remaining weaknesses are at the integration edges: process wiring and paths, health reporting, deployment and environment set-up, the unauthenticated demo admin surface, frontend build hygiene, and how strongly some claims (vector-DB independence, typecheck) are actually verified.

## Mentor Feedback Evidence

Status key: **Addressed** = current code resolves the point; **Partly** = work exists but gaps remain; **Open** = not addressed; **Contradicted** = code or docs claim it is resolved but evidence says otherwise.

| # | Mentor point | Status | Evidence in the current code |
|---|---|---|---|
| M1 | FE and BE not separated | Addressed | `support-agent/backend/` (Python) and `support-agent/frontend/` (React/TS) are separate packages with separate build files; the frontend talks only over HTTP/SSE (`frontend/src/api/client.ts`). Rule 1 in support-agent/CLAUDE.md. |
| M2 | Single large file | Addressed | Largest source files: seed.py 330, db_viewer.py 269, admin.py 263, llm.py 261 lines. docs/ai-dlc/work-plan.md records the split of `ui/app.py` and `ui/static/app.js`; neither exists any more. |
| M3 | All-Python UI | Addressed | UI is React 18 + TypeScript + Tailwind (`frontend/src/**/*.tsx`). The backend serves no HTML except an optional static mount of the built bundle (`app/main.py:48-51`). |
| M4 | No component hierarchy | Addressed | `pages/SupportChatPage.tsx` composes `components/{layout,chat,inspector,modals}`; data access isolated in `hooks/` and `api/client.ts`; shared types in `types/api.ts`. |
| M5 | Oversized page files | Addressed | Page file is 74 lines; largest component `DatabaseModal.tsx` 125 lines. |
| M6 | One root launch script | Open | No launcher exists at the workspace root or in `support-agent/`. Start-up is 6+ manual steps (README: compose db, seed, migrate, ingest, uvicorn, npm). `docker compose up --build` is the only one-command path and it does not initialise the database (no seed/migrate/ingest service). |
| M7 | Non-standard folder structure | Partly | Inside `support-agent/` the layout is conventional (backend/, frontend/, infra/, docs/). But the workspace root `FDE_new/` is not a repository and nests the project one level down; `.github/` and `.gitignore` only work if `support-agent/` becomes the repo root. `backend/` mixes app, CLI scripts and MCP servers that rely on script-directory imports. |
| M8 | Author could not find FE code | Partly | FE is now in `support-agent/frontend/src/` and README lists it, but three setup guides (SETUP.md, RAG_SETUP.md, AGENT_SETUP.md) still point to `uvicorn ui.app:app` and a root `requirements.txt` that no longer exist, which sends readers to the old layout. |
| M9 | Context management absent | Partly | `agent/context_manager.py` budgets the payload (28,000 chars, 8 recent units by default), keeps tool-call pairs atomic and adds a rolling summary; tested in tests/test_context_manager.py. Gaps: `PolicyAgent.messages` grows without bound in memory (only the copy sent is trimmed); the summary keeps only `E\d{4,}` order IDs, tool names and 120-char snippets (no amounts, refund outcomes or ticket numbers); one oversized unit can exceed the budget; sessions live only in process memory and `chat_turns` is write-only (no recovery). |
| M10 | First screen / sidebar bad impression, no design research | Partly | Inspector starts collapsed (`SupportChatPage.tsx:17`); the empty state shows a welcome and 4 suggestion chips. docs/design-system.md (10 lines) states goals but contains no research, references, personas or accessibility criteria. The TopBar still shows operator tools (Database, Reset, MCP status) to customers; "DM Sans" is named but never loaded; there are no `data-testid` attributes and no visual or accessibility tests. |
| M11 | Thin docs | Partly | README, api-contract.md, deployment.md, design-system.md and ai-dlc docs exist, but they are short (10-30 lines each), three setup guides are stale and contradict README, api-contract.md omits 8 implemented endpoints, and there is no troubleshooting or operations guide. Module docstrings in the backend are good. |
| M12 | No cloud deploy plan | Partly | docs/deployment.md (22 lines) names candidate platforms and 4 steps; Dockerfiles and nginx config exist. No IaC, no environment matrix, no secrets wiring, no DB migration job, no CI deploy stage, no rollback, no cost or scaling notes. Root `skills-lock.json` pins Vercel deploy skills, but the project has no Vercel configuration, and the backend's stdio MCP children and long SSE streams do not fit serverless functions. |
| M13 | POC-level | Partly | Domain rules, idempotency, concurrency and audit are production-minded. POC signals: hard-coded demo customers, sign-in by picking an email, unauthenticated admin endpoints, in-memory sessions, unpinned dependencies, no lockfile, no lint, no coverage gate, no observability beyond stderr prints. |
| M14 | Unstable features incl. failing deployment integration | Partly / Contradicted **(static)** | `app/config.py:8` sets `BACKEND_ROOT = parents[2]` (support-agent/ locally, `/` in the Docker image), so `services/mcp_manager.py:27` looks for `servers.json` in the wrong folder and `api/admin.py:25` runs the reset scripts from the wrong working directory. In Docker Compose the DB is also never seeded or migrated. The frontend `npm run build` likely fails on `import.meta.env` without a `vite-env.d.ts`. The work-plan marks the restructure complete, while its own "Remaining local verification" boxes are unchecked. |
| M15 | System likely to behave unexpectedly | Partly **(static)** | When MCP start-up fails the exception escapes outside the per-server `try` (mcp_manager.py:27-48), the agent runs with zero tools, its automatic escalation also fails, and `/health/ready` still says `ready` because it only counts servers marked `down` (health.py:22). Several errors are swallowed (`session_store.py:53`, observer `_emit` methods, `tools.py:28`). Knowledge tab shows empty passages because of the `content`/`text` field mismatch. |
| M16 | Unverified: bot answers from vector DB after source files are removed | Partly / Contradicted | At query time the code reads only the database: `retriever.py:42-56` and `knowledge_server.py:38` query `kb_chunks`; nothing opens `knowledge/*.md`. However: (a) `rag/ingest.py:42-44` deletes chunks whose source file is missing, and `/api/reset` runs ingest, so removing the files and pressing Reset empties or shrinks the knowledge base; (b) `tests/test_rag.py:155` monkeypatches `ingest.KNOWLEDGE_DIR` but never calls ingest and never removes the real files, so it does not exercise the removal scenario; (c) the end-to-end check (agent answer, not just retrieval) after removal is not tested; (d) the suite needs Postgres and the work-plan shows it has not been run locally. |

## Quality Ratings (code-analysis-guide scale)

| Indicator | Rating | Evidence |
|---|---|---|
| Naming clarity | good | Descriptive names and docstrings throughout backend and frontend |
| Function size | fair | Most functions are short; `admin.run_scenarios` (about 90 lines of literal scenarios), `checker.code_checks` (about 45 lines), `PolicyAgent._loop`, `db_viewer.DB_TABLES` are long |
| Error handling | fair | Tool boundary is excellent (`run_tool` audits every outcome, typed codes); app edges swallow errors silently and mask start-up failure |
| Test presence | fair | Strong backend suite (tools, rules, concurrency, RAG, agent pipeline with scripted LLM); no frontend tests; no coverage measurement; no test of the web app's lifespan/MCP start-up |
| Duplication | fair | MCP start-up implemented twice; `.env` loading in five modules; context settings read in two places |
| Dead code | good | Little dead code; stale comment `seed.py:212`; `services/context_manager.py` is only a re-export |

## Test Coverage

- **Backend**: 10 test modules plus conftest.py and scripted.py, about 1,740 lines. Covered: ownership and not-found masking, every refund denial code, window and limit boundaries, cumulative limit, idempotency, concurrent refunds, gateway decline and both timeouts, store credit, lost packages, escalation limits, email rate limit, RAG chunking/ingest/retrieval quality gate (hash embedder), agent loop, triage validation, checker code checks and model review, hand-over, call counting, ContextManager, route registration, DB viewer whitelist and SQL-injection attempts, reset subprocess under a selector loop.
- **Not covered**: FastAPI lifespan with real MCP servers, `/api/chat/stream` SSE end to end, `/api/reset` end to end (the test runs `-c` snippets, not the real scripts and working directory), readiness with missing servers, removal-plus-re-ingest of knowledge files, frontend behaviour, real embedding quality (only via the manual `eval_retrieval.py`).
- **Coverage tooling**: none. The org default floor for `mvp`/`feature` scopes (80% line coverage in CI) cannot currently be measured.

## Linting and Formatting

- No linter or formatter configuration for Python (no ruff/black/flake8 config) or TypeScript (no ESLint/Prettier). CI does not lint.
- `npm run typecheck` runs `tsc --noEmit` against the root `tsconfig.json`, which has `"files": []` and only project references, so it very likely type-checks nothing **(static)**. `npm run build` uses `tsc -b`, which does check `src/`.

## CI/CD

- `support-agent/.github/workflows/ci.yml`: backend tests with a pgvector service, frontend `npm install` + typecheck + build. No lint, coverage, image build, security scan, or deploy job. `npm install` without a lockfile is not reproducible.
- The workspace is not a git repository, so CI has never run from here.

## Documentation Quality

| Document | State |
|---|---|
| README.md | Current, concise quick start |
| docs/api-contract.md | Current for listed endpoints; omits 8 implemented ones; no error format or examples |
| docs/deployment.md | Outline only (see M12) |
| docs/design-system.md | Goals only (see M10) |
| docs/ai-dlc/*.md | Intent is clear; work-plan marks items done that are not verified |
| SETUP.md, RAG_SETUP.md, AGENT_SETUP.md | Stale (old `ui.app`, root requirements, root-relative script paths) |
| CLAUDE.md, AGENTS.md, .claude/rules/*.md | Useful guardrails for coding agents |
| Code docstrings | Good, especially agent/ and mcp_server/ |

## Security Observations

- **Unauthenticated admin and console endpoints** (`/api/reset`, `/api/call`, `/api/gateway`, `/api/race`, `/api/gateway-demo`, `/api/scenarios/run`, table dumps) are reachable through the nginx `/api/` proxy. `/api/call` accepts any `customer_email`, which bypasses the identity-injection rule enforced for the agent.
- **Sign-in is simulated**: the browser chooses a demo email in `POST /api/chat/start`; acceptable for a demo, not for any real deployment.
- **Secrets**: none hard-coded; keys come from `.env` (gitignored). Demo DB credentials `support/support` appear in compose, CI and code defaults.
- **Prompt-injection hygiene**: prompts tell every agent to treat tool output and documents as data; the checker's model review must quote the draft; identity and idempotency keys are not model-controlled.
- **SQL**: parameterised everywhere; DB viewer uses a whitelist; `limit` is clamped before being formatted into SQL.
- **CORS**: `allow_credentials=True` with configurable origins; fine for the defaults.
- **Vendored skill** `design-taste-frontend` carries a reported critical security-scan finding (AGENTS.md); its scripts must not be executed.

## Technical Debt Register

| ID | Debt | Location | Impact |
|---|---|---|---|
| TD1 | `BACKEND_ROOT` one level too high **(static)** | backend/app/config.py:8 | MCP servers and Reset fail in the web app and Docker |
| TD2 | MCP start-up failure masked; readiness ignores missing servers | services/mcp_manager.py:26-58, api/health.py:22 | Silent tool-less agent |
| TD3 | Unauthenticated admin/console API exposed by nginx | app/api/tools.py, admin.py, infra/nginx.conf | Anyone can reset data or act as any customer via `/api/call` |
| TD4 | Frontend `KnowledgePassage` field drift (`content`/`score` vs `text`/`similarity`) | frontend/src/types/api.ts:44, components/inspector/KnowledgeTab.tsx | Empty knowledge passages in the Inspector |
| TD5 | Typecheck script checks nothing; missing `vite-env.d.ts`; no lockfile **(static)** | frontend/tsconfig.json, package.json | False green typecheck; likely build failure |
| TD6 | Ingest deletes chunks of removed files; weak removal test | backend/rag/ingest.py:42-44, tests/test_rag.py:155 | Vector-DB independence not proven for the reset path |
| TD7 | Unbounded `PolicyAgent.messages`; thin summary; in-memory sessions | agent/policy_agent.py, agent/context_manager.py, services/session_store.py | Memory growth; lost facts after compaction; no multi-replica |
| TD8 | No DB initialisation in Compose; no cloud IaC or deploy stage | docker-compose.yml, docs/deployment.md, ci.yml | Deployment not reproducible |
| TD9 | Unpinned Python deps; `httpx` undeclared | backend/requirements.txt | Non-reproducible builds |
| TD10 | Swallowed exceptions | services/session_store.py:53, orchestrator.py:85, policy_agent.py:84, api/tools.py:28 | Failures invisible |
| TD11 | Duplicate MCP start-up and `.env` loading | services/mcp_manager.py, agent/mcp_tools.py, 5 modules | Drift risk |
| TD12 | Private-member calls across classes | agent/orchestrator.py:167-172 | Fragile coupling |
| TD13 | Stale setup docs | SETUP.md, RAG_SETUP.md, AGENT_SETUP.md | Misleads readers (M8, M11) |
| TD14 | No lint/format/coverage tooling | backend, frontend, CI | Quality not enforced |
| TD15 | Operator controls on the customer first screen | frontend/src/components/layout/TopBar.tsx | Confusing first impression (M10) |
