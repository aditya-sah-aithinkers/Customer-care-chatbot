# Architecture

Paths are relative to `support-agent/` unless noted.

## Architecture Analysis

### System Overview

A React single-page app calls a FastAPI backend. The backend runs a three-step agent pipeline (Triage, Policy, Checker) and reaches shop data through five MCP tool servers. Everything is stored in one Postgres database with pgvector.

### Architectural Style

A modular monolith with child processes. One FastAPI process holds the agents and starts the five MCP servers as subprocesses over stdio (`backend/app/services/mcp_manager.py`). Compose runs `db`, `init`, `backend` and `frontend`.

### Component Relationships

```mermaid
flowchart LR
  UI[React Chat Frontend] --> API[Backend HTTP API]
  API --> AG[Agent Runtime]
  API --> DB[(Postgres and pgvector)]
  AG --> LLM[LLM provider]
  AG --> MCP[MCP Tool Servers]
  API --> MCP
  MCP --> DB
  MCP --> RAG[RAG Pipeline]
  RAG --> DB
  SEED[Database Schema and Seed] --> DB
  SEED --> RAG
```

Text fallback: the frontend calls the API. The API uses the agent runtime, starts the MCP servers and reads the database. The agent runtime calls the LLM and the MCP tools. The knowledge MCP server uses the RAG retriever. RAG ingest and the MCP servers share the database pool. Database setup also runs ingest.

### MCP server launch

`backend/servers.json:3-7` lists `-m mcp_server.<name>_server`. The web app (`app/services/mcp_manager.py`) and the agent CLI (`agent/mcp_tools.py:81`) run them with `sys.executable`, working directory `backend/` (`/app` in Docker).

### Data Flow

1. The browser starts a session, then posts each message to `/api/chat/stream` and reads server-sent events.
2. Triage classifies by keyword rules, or by one model call.
3. The policy agent calls tools. The server side adds `customer_email` and idempotency keys (`McpTools.prepare_args`).
4. The checker runs code checks, and a model review for policy answers. A repeated rejection hands the case to a human.
5. The turn is stored in `chat_turns`; a session lost on restart is rebuilt from it.

### Key Design Decisions

- Business rules are enforced inside MCP tools, not in prompts.
- Refunds are two-phase (reserve under a row lock, then settle) with idempotency keys.
- `agent/` does not import `app/`, so it also runs from the CLI.
- Knowledge answers come only from `kb_chunks`, never from the files at query time.
- Operator routes are listed in one place (`app/operator_auth.py:27-42`) and also blocked in `infra/nginx.conf:13-24`.

### Improvement Opportunities

For the current intent:

- The Compose project name is implicit. A top-level `name:` would tie the data volumes to the project instead of the folder.
- Repository checks assume the app folder sits one level below the repository root (`code-structure.md`).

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
  A->>O: handle the message
  O->>O: triage
  O->>M: tool calls from the policy agent
  M->>D: read and write
  M-->>O: results
  O->>O: checker, may revise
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

### Local stack start

```mermaid
flowchart TD
  D[db healthy] --> I[init runs db.init_db]
  I --> S[schema, migrations and seed if tables are missing]
  I --> R[rag.ingest if kb_chunks is empty]
  S --> B[backend healthy]
  R --> B
  B --> F[frontend nginx on port 3000]
```

Text fallback: the database starts; the one-shot `init` service fills only what is missing; then the backend starts and must be ready (database and all MCP servers) before the frontend starts.
