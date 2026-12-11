# Current architecture

## Repository separation

- **`backend/` (Python 3.11):**
  - `backend/app/`: Modular FastAPI HTTP layer (`main.py`, `config.py`, `dependencies.py`, `schemas.py`, `api/{health,chat,db_viewer,tools,admin,admin_demos,scenarios}.py`, `services/{mcp_manager,context_manager,session_store,scenario_cases}.py`).
  - `backend/agent/`: Sequential orchestrator (`triage -> policy_agent -> checker`), `ContextManager` for runtime token budgeting & compaction, and OpenAI-compatible LLM wrapper.
  - `backend/mcp_server/`: Five stdio MCP servers (`orders`, `payments`, `shipping`, `tickets`, `knowledge`).
  - `backend/rag/` & `backend/knowledge/`: Markdown chunking, pgvector ingestion (`kb_chunks`), and retrieval evaluation.
  - `backend/db/`: PostgreSQL schema, deterministic seed, and SQL migrations (`002`–`005`).
- **`frontend/` (React 18 + TypeScript + Vite + Tailwind):**
  - Chat-first UI (`SupportChatPage`) with a collapsible `InspectorDrawer` (`FlowDiagram`, `TimelineTab`, `KnowledgeTab`, `AccountTab`), `DatabaseModal`, and `ResetModal`.
  - Communicates strictly with `backend/` via `docs/api-contract.md` (REST + SSE).
- **`infra/`:** `backend.Dockerfile`, `frontend.Dockerfile`, `nginx.conf`, and `docker-compose.yml`.

## Runtime flow

1. **Triage** classifies the request and filters off-topic messages.
2. **Policy agent** uses `ContextManager.fit_messages()` to budget conversation history, calls MCP tools, and drafts a reply.
3. **Checker** validates claims against tool evidence and retrieved passages (`kb_chunks` in pgvector).
4. **Session persistence:** Every turn is stored best-effort in `chat_turns` (migration `005_chat_turns.sql`); a failed save is logged and the reply still goes out. After a backend restart, the next message on a session id rebuilds the session from its stored turns (once per id, folded into the agent's summary only, one customer email), unless its last turn is more than 24 hours old; sessions idle in memory also expire after 24 hours. An unknown, expired or mixed session gets 404 `SESSION_NOT_FOUND`. Reset deletes all stored chat history, so every earlier session ends.

## Development approach

AI-DLC planning docs live in `docs/ai-dlc/`, and Claude Code control rules live in `CLAUDE.md` and `.claude/rules/`.
