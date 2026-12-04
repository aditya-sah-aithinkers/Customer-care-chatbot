# Code Structure

## Repository Layout

The workspace root `FDE_new/` is not a git repository. All application code sits one level down in `support-agent/`, which is laid out as a repository root (it has its own `.gitignore`, `.github/`, `README.md`). AI-DLC's install (`.claude/`, `aidlc/`) and vendored third-party skills (`.agents/`) are not part of the application.

```text
FDE_new/
  skills-lock.json                 pins vendored Vercel agent skills (tooling, not app code)
  support-agent/
    README.md, SETUP.md, RAG_SETUP.md, AGENT_SETUP.md, AGENTS.md, CLAUDE.md
    .claude/rules/{backend,frontend,rag-and-safety}.md   project rules for coding agents
    .env.example, .gitignore, .claudeignore, skills-lock.json, docker-compose.yml
    .github/workflows/ci.yml
    docs/{api-contract,deployment,design-system}.md, docs/ai-dlc/{intent,architecture,work-plan}.md
    infra/{backend.Dockerfile,frontend.Dockerfile,nginx.conf}
    backend/
      pyproject.toml, requirements.txt, servers.json
      app/        main.py config.py dependencies.py schemas.py
                  api/{health,chat,db_viewer,tools,admin}.py
                  services/{mcp_manager,session_store,context_manager}.py
      agent/      orchestrator.py triage.py policy_agent.py checker.py context_manager.py
                  llm.py mcp_tools.py prompts.py util.py chat.py check_llm.py
      mcp_server/ orders_server.py payments_server.py shipping_server.py tickets_server.py
                  knowledge_server.py common.py db.py policy.py refund_service.py
                  mock_gateway.py retriever.py embedder.py chunker.py
      rag/        ingest.py eval_retrieval.py eval_questions.json
      knowledge/  7 policy Markdown files
      db/         schema.sql seed.py apply_migrations.py migrations/002-005*.sql
      tests/      conftest.py scripted.py test_*.py (10 test modules)
    frontend/
      package.json index.html vite.config.ts tsconfig*.json tailwind.config.js postcss.config.js
      src/  main.tsx App.tsx index.css
            pages/SupportChatPage.tsx
            components/chat/{ChatPane,Composer,CustomerSwitcher,MessageList,SuggestionChips}.tsx
            components/inspector/{AccountTab,FlowDiagram,KnowledgeTab,TimelineTab}.tsx
            components/layout/{InspectorDrawer,TopBar}.tsx
            components/modals/{DatabaseModal,ResetModal}.tsx
            hooks/{useChatStream,useCustomers,useSystemStatus}.ts
            api/client.ts
            types/api.ts
```

## File Classification

| Category | Files |
|---|---|
| Controller/Handler | backend/app/api/*.py (5 routers); MCP tool functions in mcp_server/*_server.py |
| Service/UseCase | agent/orchestrator.py, triage.py, policy_agent.py, checker.py; mcp_server/refund_service.py, retriever.py; app/services/mcp_manager.py, session_store.py |
| Model/Entity | app/schemas.py (4 Pydantic request models); dataclasses `Turn`, `AgentResult`, `Triage`, `LLMConfig`; frontend src/types/api.ts |
| Repository/DAO | inline SQL in mcp_server/*.py, app/api/chat.py, db_viewer.py, tools.py, admin.py; mcp_server/db.py (pool) |
| Utility/Helper | agent/util.py, mcp_server/common.py, chunker.py, embedder.py, policy.py (pure rule functions) |
| Configuration | app/config.py, app/dependencies.py, servers.json, pyproject.toml, .env.example, vite/tsconfig/tailwind/postcss configs |
| Adapter | agent/llm.py (LLM providers), agent/mcp_tools.py (MCP to OpenAI tool schema), mcp_server/mock_gateway.py |
| Migration | db/schema.sql, db/migrations/002-005, db/apply_migrations.py, db/seed.py |
| CLI | agent/chat.py, agent/check_llm.py, rag/ingest.py, rag/eval_retrieval.py, db/seed.py |
| Test | backend/tests/* |
| UI component | frontend/src/components/**, pages/SupportChatPage.tsx |
| Static/Asset | backend/knowledge/*.md, frontend/index.html, index.css |
| Infrastructure | infra/*, docker-compose.yml, .github/workflows/ci.yml |

## Code Patterns

- **Tool pattern** (mcp_server/common.py): each tool defines `work(cur)` and calls `run_tool(name, email, order_id, args, work)`, which wraps a transaction plus a savepoint, writes one audit row for every outcome, and maps `ToolError` to `{success: False, code, message}`.
- **Two-phase refund** (refund_service.py): reserve `pending` under `FOR UPDATE`, settle afterwards; idempotent by key at both the refunds table and the gateway ledger.
- **Observer events**: orchestrator and policy agent call `on_event(dict)`; the HTTP layer forwards them to an `asyncio.Queue` and on to SSE; the CLI prints them.
- **Mode switches** via environment (`AGENT_TRIAGE`, `AGENT_CHECKER`, `LLM_PROVIDER`, `EMBEDDING_PROVIDER`).
- **Module-level singletons** in app/dependencies.py (`agent_tools`, `manager`, `session_store`, lazy `LLM`).
- **Frontend**: page composes presentational components; data access only in `api/client.ts` and hooks; SSE parsed manually from a `fetch` stream.
- **Import style**: backend modules run from `backend/` with `pythonpath = ["."]`; MCP servers and rag scripts rely on script-directory imports (`import policy`, `from db import pool`) or `sys.path.insert`.

## Size Profile (lines)

| Area | Largest files |
|---|---|
| backend/app | db_viewer.py 269, admin.py 263, chat.py 159 |
| backend/agent | llm.py 261, checker.py 227, policy_agent.py 205, orchestrator.py 173 |
| backend/mcp_server | common.py 143, payments_server.py 136, refund_service.py 133 |
| backend/db | seed.py 330 |
| backend/tests | test_multi_agent.py 346, test_agent.py 291, test_tools.py 284 |
| frontend/src | DatabaseModal.tsx 125, types/api.ts 118, useChatStream.ts 112; all others 83 or fewer |

## Structural Notes

- Backend layering is mostly clean: `agent/` does not import `app/`; `app/` imports `agent/`. One exception: `app/services/context_manager.py` is a 4-line re-export of `agent.context_manager`.
- MCP start-up is implemented twice (app/services/mcp_manager.py and agent/mcp_tools.py `__aenter__`).
- `.env` loading is repeated in app/config.py, agent/llm.py, mcp_server/db.py, db/seed.py, db/apply_migrations.py.
- `app/config.py` derives `BACKEND_ROOT` with `parents[2]`, one level too high (see code-quality-assessment.md).
