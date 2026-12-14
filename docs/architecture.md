# Architecture overview

## Components

```mermaid
flowchart LR
  B[Browser: React UI] -->|REST + SSE| N[nginx]
  N --> A[FastAPI backend]
  A --> O[Orchestrator: Triage -> Policy -> Checker]
  O -->|stdio MCP| M[5 MCP servers]
  M --> P[(Postgres + pgvector)]
  A --> P
```

Text fallback: browser -> nginx (port 3000 in Compose, Vite on 5173 in dev) -> FastAPI (port
8000) -> orchestrator -> MCP servers (orders, payments, shipping, tickets, knowledge) ->
Postgres with pgvector. The backend also reads and writes chat turns in Postgres directly.

| Part | Path | Role |
|---|---|---|
| UI | `frontend/src/` | Customer chat; operator tools only when operator mode is on and signed in |
| HTTP layer | `backend/app/` | Routes (`backend/app/api/`), services (`backend/app/services/`), config, operator access (`backend/app/operator_auth.py`) |
| Agents | `backend/agent/` | `triage.py`, `policy_agent.py`, `checker.py`, run by `orchestrator.py` |
| Context | `backend/agent/context_manager.py` | Bounds history (50 messages, 4,000-char tool results, `MAX_CONTEXT_CHARS`) and folds old turns into a summary |
| MCP servers | `backend/mcp_server/` | Tools over the shop data; started by `backend/app/services/mcp_manager.py` from `backend/servers.json` as modules (`python -m mcp_server.<name>`) |
| RAG | `backend/rag/`, `backend/knowledge/` | Markdown policies chunked and embedded into `kb_chunks`; the knowledge server searches them with `backend/rag/retriever.py` |
| Database | `backend/db/` | Schema, seed and numbered migrations |
| Proxy | `infra/nginx.conf` | Serves the UI, forwards public API paths, answers 404 for operator paths |

## Request flow (one chat message)

1. `POST /api/chat/start` opens a session for a customer email.
2. `POST /api/chat/stream` sends a message and receives SSE events.
3. Triage classifies the message (keyword rules first, the model only when unsure) and stops
   off-topic messages.
4. Policy searches the policy knowledge base and calls MCP tools to draft a reply.
5. Checker validates amounts, order and ticket numbers and refund claims against what the tools
   returned, and (for policy answers) has the model review the draft. A rejected draft is
   revised once; a second rejection opens a ticket for a human.
6. The reply and the turn are stored in `chat_turns`, so a session survives a backend restart.

## Sessions

Every turn is stored best-effort in `chat_turns` (migration `005_chat_turns.sql`); a failed save is logged and the reply still goes out. After a backend restart, the next message on a session id rebuilds the session from its stored turns (once per id, folded into the agent's summary only, one customer email), unless its last turn is more than 24 hours old; sessions idle in memory also expire after 24 hours. An unknown, expired or mixed session gets 404 `SESSION_NOT_FOUND`. Reset deletes all stored chat history, so every earlier session ends.

## Boundaries

- Strict frontend/backend split: no HTML in `backend/`, no SQL or business rules in
  `frontend/`; all API and SSE calls live in `frontend/src/api/` and `frontend/src/hooks/`
  (checked by `scripts/checks/architecture.py`).
- `backend/app/main.py` is wiring only; `backend/agent/` does not import `backend/app/`.
- The backend folders are Python packages: code imports by package name (`mcp_server.policy`,
  `rag.retriever`), no file edits `sys.path`, and commands run from `backend/` with `python -m`.
- Tests of the application are in `backend/tests/`; tests of the repository tooling (check
  scripts, hooks, docs, nginx config) are in `scripts/tests/`. One `pytest` run covers both.
- Retrieval reads `kb_chunks` only, never the Markdown files at runtime. The knowledge base
  changes only through `python -m rag.ingest` (`--sync` removes deleted files).
- Payload changes update [api-contract.md](api-contract.md) and `backend/app/schemas.py` first.
- Health: `/health/live` (process up) and `/health/ready` (database and every MCP server up).
