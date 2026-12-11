# Architecture

Paths are relative to `support-agent/` unless noted.

## Architecture Analysis

### System Overview

A React single-page app calls a FastAPI backend. The backend runs a three-step agent pipeline (Triage, Policy, Checker) and reaches shop data through five MCP tool servers. Everything is stored in one Postgres database with pgvector.

### Architectural Style

A modular monolith with child processes. One FastAPI process holds the agents and starts five MCP servers as subprocesses over stdio (`backend/app/services/mcp_manager.py`). Compose runs `db`, `init`, `backend` and `frontend`.

### Component Relationships

```mermaid
flowchart LR
  UI[React Chat Frontend] --> API[Backend HTTP API]
  API --> AG[Agent Runtime]
  AG --> LLM[LLM provider]
  AG --> MCP[MCP Tool Servers]
  API --> MCP
  API --> DB[(Postgres and pgvector)]
  MCP --> DB
  MCP --> EMB[retriever and embedder in mcp_server]
  EMB --> DB
  RAG[RAG Pipeline] --> EMB
  RAG --> DB
  SEED[Database Schema and Seed] --> DB
  SEED --> RAG
```

Text fallback: the frontend calls the API; the API calls the agent runtime, the MCP servers and the database; the agent runtime calls the LLM and the MCP servers; the MCP servers and the RAG pipeline use the database; the RAG pipeline reuses retriever and embedder code that sits in `mcp_server/`; database setup also runs ingest.

### How the MCP servers are launched

| Launcher | Config | Command | Working directory |
|---|---|---|---|
| Web app | `app/services/mcp_manager.py:29-35` reads `BACKEND_ROOT/servers.json` | `sys.executable` plus `args` (`:54-61`) | `BACKEND_ROOT` (`backend/`, `/app` in Docker) |
| Agent CLI and agent tests | `agent/mcp_tools.py:81` reads `ROOT/servers.json` | same (`:110-115`) | `backend/` |

- `backend/servers.json:3-7` lists `mcp_server/{orders,payments,shipping,tickets,knowledge}_server.py`.
- A server run as a script gets `mcp_server/` as `sys.path[0]`. That is why flat imports work.
- The child environment is a copy of the parent's. In Docker `PYTHONPATH=/app` (`infra/backend.Dockerfile:12`) also puts `backend/` on the path; locally it does not (pytest's `pythonpath` is not inherited).
- The web app starts them in the lifespan (`app/main.py:28`) and restarts them on reset.
- `mcp_server/knowledge_server.py:83-85` loads the embedder before `mcp.run()` (a Windows deadlock workaround).

### Data Flow

1. The browser starts a session, then posts each message to `/api/chat/stream` and reads server-sent events.
2. Triage classifies by keyword rules, or by one model call.
3. The policy agent calls tools. The server side adds `customer_email` and idempotency keys (`McpTools.prepare_args`).
4. The checker runs code checks, and a model review for policy answers. Two rejections hand the case to a human.
5. The turn is stored in `chat_turns`; a session lost on restart is rebuilt from it.

### Key Design Decisions

- Business rules are enforced inside MCP tools, not in prompts.
- Refunds are two-phase (reserve under a row lock, then settle) with idempotency keys.
- `agent/` does not import `app/`, so it also runs from the CLI.
- Knowledge answers come only from `kb_chunks`, never from the files at query time.
- Operator routes are listed in one place (`app/operator_auth.py:27-52`) and also blocked in `infra/nginx.conf:13-24`.

### Improvement Opportunities

For the folder-structure intent:

- Retrieval library code (`retriever`, `chunker`, `embedder`, `database`) sits among the server scripts and is shared with `rag/` through path edits.
- Any move to package-style imports must also change how the servers are launched, or keep their folder on the path.
- Launch logic exists twice (table above).

## Interaction Diagrams

### Chat turn

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant O as Orchestrator
  participant M as MCP servers
  participant D as Database
  B->>A: POST /api/chat/stream
  A->>O: handle(text)
  O->>O: triage
  O->>M: tool calls from the policy agent
  M->>D: read and write
  M-->>O: results
  O->>O: checker, at most one revision
  O-->>A: events and reply
  A->>D: store chat turn
  A-->>B: SSE events
```

Text fallback: the browser posts a message; the API runs the orchestrator; the policy agent uses MCP tools that read and write the database; the checker reviews the draft; the API stores the turn and streams events back.

### Refund

```mermaid
sequenceDiagram
  participant P as payments server
  participant D as Database
  participant G as mock gateway
  P->>D: lock order, apply rules, insert pending refund
  P->>G: refund with idempotency key
  G-->>P: reference, rejection or timeout
  P->>D: mark completed or failed, or leave pending
```

Text fallback: the payments server reserves the refund in one transaction, calls the gateway without a lock, then records the outcome. A timeout leaves it pending for `get_refund_status`.

### Database initialisation

```mermaid
flowchart TD
  C[compose init service] --> I[db/init_db.py]
  I --> M[apply_migrations]
  I --> S[seed]
  I --> R[rag/ingest]
  R --> E[mcp_server chunker, embedder, database]
```

Text fallback: the `init` service runs `db/init_db.py`, which creates schema, migrations and seed data and then ingests the knowledge base using modules from `mcp_server/`.
