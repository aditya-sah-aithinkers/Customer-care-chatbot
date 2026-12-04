# Current architecture

## Repository separation

- **`backend/` (Python 3.11):**
  - `app/`: Modular FastAPI HTTP layer (`main.py`, `config.py`, `dependencies.py`, `schemas.py`, `api/{health,chat,db_viewer,tools,admin}.py`, `services/{mcp_manager,context_manager,session_store}.py`).
  - `agent/`: Sequential orchestrator (`triage -> policy_agent -> checker`), `ContextManager` for runtime token budgeting & compaction, and OpenAI-compatible LLM wrapper.
  - `mcp_server/`: Five stdio MCP servers (`orders`, `payments`, `shipping`, `tickets`, `knowledge`).
  - `rag/` & `knowledge/`: Markdown chunking, pgvector ingestion (`kb_chunks`), and retrieval evaluation.
  - `db/`: PostgreSQL schema, deterministic seed, and SQL migrations (`002`–`005`).
- **`frontend/` (React 18 + TypeScript + Vite + Tailwind):**
  - Chat-first UI (`SupportChatPage`) with a collapsible `InspectorDrawer` (`FlowDiagram`, `TimelineTab`, `KnowledgeTab`, `AccountTab`), `DatabaseModal`, and `ResetModal`.
  - Communicates strictly with `backend/` via `docs/api-contract.md` (REST + SSE).
- **`infra/`:** `backend.Dockerfile`, `frontend.Dockerfile`, `nginx.conf`, and `docker-compose.yml`.

## Runtime flow

1. **Triage** classifies the request and filters off-topic messages.
2. **Policy agent** uses `ContextManager.fit_messages()` to budget conversation history, calls MCP tools, and drafts a reply.
3. **Checker** validates claims against tool evidence and retrieved passages (`kb_chunks` in pgvector).
4. **Session persistence:** Active turns are persisted best-effort to `chat_turns` when migration `005_chat_turns.sql` is applied.

## Development approach

AI-DLC planning docs live in `docs/ai-dlc/`, and Claude Code control rules live in `CLAUDE.md` and `.claude/rules/`.
