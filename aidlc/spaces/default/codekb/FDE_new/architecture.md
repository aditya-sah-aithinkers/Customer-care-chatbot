# Architecture

## Architecture Analysis

### System Overview

A two-tier web application under `support-agent/` (the workspace root `FDE_new/` holds only that folder plus tooling):

- **Frontend** (`support-agent/frontend/`): React 18 + TypeScript SPA built with Vite, styled with Tailwind. Talks to the backend only through REST and one SSE endpoint.
- **Backend** (`support-agent/backend/`): one FastAPI process that hosts the HTTP API and the agent runtime, and spawns five MCP tool servers as stdio child processes.
- **Database**: PostgreSQL 16 with pgvector. It holds shop data, audit log, mock gateway state, chat turns and the RAG knowledge base (`kb_chunks`).
- **External**: an OpenAI-compatible LLM endpoint (Gemini, Groq, local Ollama, or custom).

### Architectural Style

Modular monolith with process-isolated tool servers. Evidence: a single uvicorn process (`app.main:app`) imports `agent/` directly; MCP servers run as separate Python processes launched from `servers.json` and share the same database through their own connection pool (`mcp_server/db.py`). There are no separate deployable services besides frontend, backend and database (`docker-compose.yml`).

### Component Relationships

```mermaid
flowchart LR
  subgraph Browser
    UI["React SPA - SupportChatPage"]
  end
  subgraph Backend["FastAPI process (backend/app)"]
    API["Routers: health, chat, db_viewer, tools, admin"]
    SS["SessionStore (in memory)"]
    ORC["SupportOrchestrator"]
    TRI["Triage"]
    POL["PolicyAgent + ContextManager"]
    CHK["Checker"]
    MT["McpTools client adapter"]
    MM["McpManager"]
  end
  subgraph MCP["MCP stdio child processes (backend/mcp_server)"]
    ORD["orders"]
    PAY["payments"]
    SHP["shipping"]
    TKT["tickets"]
    KNW["knowledge (RAG)"]
  end
  DB[("PostgreSQL + pgvector")]
  LLM["OpenAI-compatible LLM"]
  UI -- "REST + SSE /api" --> API
  API --> SS
  API --> ORC
  ORC --> TRI
  ORC --> POL
  ORC --> CHK
  TRI --> LLM
  POL --> LLM
  CHK --> LLM
  POL --> MT
  MM -- "starts and attaches" --> MT
  MT --> ORD
  MT --> PAY
  MT --> SHP
  MT --> TKT
  MT --> KNW
  ORD --> DB
  PAY --> DB
  SHP --> DB
  TKT --> DB
  KNW --> DB
  API -- "db viewer, customers, health" --> DB
```

<!-- Text fallback: Browser SPA calls FastAPI routers over REST/SSE. Routers use the in-memory SessionStore and create one SupportOrchestrator per chat. The orchestrator runs Triage, then PolicyAgent (with ContextManager), then Checker; all three may call the LLM. PolicyAgent calls tools through McpTools, which McpManager attaches to five MCP stdio processes (orders, payments, shipping, tickets, knowledge). Every MCP server and some routers read and write PostgreSQL + pgvector. -->

### Data Flow

1. The browser selects a demo customer; `POST /api/chat/start` creates a session id in `SessionStore` (in-process dict, LRU-bounded to 200).
2. `POST /api/chat/stream` starts a background task that runs `SupportOrchestrator.handle` and pushes progress events into an `asyncio.Queue`; the response streams them as SSE with 15-second keep-alives.
3. The policy agent sends `ContextManager.fit_messages(messages)` plus a tool menu (customer_email and idempotency_key removed) to the LLM; tool calls go through `McpTools.prepare_args`, which injects the session's email and a derived idempotency key.
4. Each MCP tool runs inside a database transaction via `common.run_tool`, writes one `audit_log` row for every outcome, and returns `{success, code, message, ...}`.
5. Refunds are two-phase: reserve a `pending` row under an order row lock, then settle against `mock_gateway` outside the lock.
6. After the reply, the turn is written best-effort to `chat_turns`.
7. RAG: `rag/ingest.py` chunks `knowledge/*.md`, embeds and upserts into `kb_chunks`; `search_policy` queries only `kb_chunks` (vector `<=>` + `tsvector`) and fuses ranks.

### Key Design Decisions

| Decision | Implication |
|---|---|
| Business rules enforced in tool code, not prompts (policy.py, refund_service.py) | A tricked model cannot bypass refund limits; tests can check rules directly |
| Identity injected server-side (mcp_tools.py `prepare_args`) | The model never chooses which customer it acts for |
| Derived idempotency keys | Retries cannot pay twice; same request gives the same key |
| Checker with code checks + quoted-evidence model review | Invented amounts/orders/tickets are caught deterministically; model rejections must quote the draft |
| Rules-first triage and selective model review ('auto' modes) | Fewer LLM calls, important on CPU-only Ollama |
| MCP servers as stdio subprocesses of the API | Simple local setup; ties tool lifetime to the API process and blocks serverless hosting |
| In-memory session store | Single-replica only; chats are lost on restart |

### Improvement Opportunities

- Fix the backend root path (`app/config.py:8` uses `parents[2]`), make MCP start-up failure visible, and make `/health/ready` fail when expected servers are missing.
- Protect or remove the admin/console endpoints from the customer-facing deployment.
- Externalise session state (or rebuild from `chat_turns`) before running more than one replica.
- Add a database initialisation job to Compose/cloud deployment and a cloud IaC plan.
- Remove the duplicated MCP start-up code path and centralise `.env` loading.

## Interaction Diagrams

### Chat message (happy path: refund request)

```mermaid
sequenceDiagram
  participant U as Browser (useChatStream)
  participant A as FastAPI chat router
  participant S as SessionStore
  participant O as SupportOrchestrator
  participant T as Triage
  participant P as PolicyAgent
  participant L as LLM
  participant M as MCP payments/orders
  participant C as Checker
  participant D as PostgreSQL
  U->>A: POST /api/chat/stream {session_id, message}
  A->>S: get(session_id)
  A-->>U: SSE start
  A->>O: handle(text, on_event=queue.put)
  O->>T: rule_triage(text)
  T-->>O: intent refund_request (rules, no model call)
  O-->>U: SSE stage, triage
  O->>P: ask(text, hint)
  P->>L: complete(fit_messages, tool menu)
  L-->>P: tool call get_order_status
  P->>M: call_tool (email and key injected)
  M->>D: transaction + audit_log row
  M-->>P: result
  P-->>U: SSE tool_start, tool_end
  P->>L: complete(...)
  L-->>P: draft reply text
  O->>C: code_checks(draft, evidence)
  C-->>O: approved
  O-->>U: SSE check
  A->>D: insert chat_turns (best effort)
  A-->>U: SSE reply {text, steps, model, elapsed_ms}
```

<!-- Text fallback: Browser posts the message; the chat router looks up the session and streams SSE. The orchestrator runs rule triage (no model call for clear cases), then the policy agent loops: LLM call, MCP tool call with injected identity (each tool call runs in a DB transaction and writes an audit row), next LLM call, until a text draft. The checker runs code checks and approves. The router stores the turn in chat_turns and sends the final reply event. -->

### Policy question with RAG, rejection and hand-over

```mermaid
sequenceDiagram
  participant O as SupportOrchestrator
  participant P as PolicyAgent
  participant K as MCP knowledge
  participant D as kb_chunks (pgvector)
  participant C as Checker
  participant L as LLM
  participant TK as MCP tickets
  O->>P: ask("Can I return a gift card?")
  P->>K: search_policy(query)
  K->>D: vector search + keyword search
  D-->>K: candidates
  K-->>P: fused passages, confident flag
  P-->>O: draft reply
  O->>C: code_checks, then review_with_model
  C->>L: draft + evidence
  L-->>C: rejected with quoted problem
  O->>P: revise(problems)
  P-->>O: revised draft
  O->>C: check again
  C-->>O: rejected again
  O->>P: _hand_over("checker_rejected")
  P->>TK: create_escalation
  TK-->>P: escalation_id
  P-->>O: reply with ticket number
```

<!-- Text fallback: For a policy question the policy agent calls search_policy, which queries only kb_chunks with hybrid search and returns passages plus a confidence flag. The checker runs code checks and a model review; a rejection must quote the draft. The policy agent revises once; if the second draft is also rejected the orchestrator hands over by creating an escalation ticket and replies with the ticket number. -->

### Web app start-up (as written, static reading)

```mermaid
flowchart TD
  S["uvicorn app.main:app"] --> L["lifespan: McpManager.start()"]
  L --> R["read BACKEND_ROOT/servers.json"]
  R -->|"file found"| P["spawn 5 MCP stdio servers"]
  P --> AT["McpTools.attach(sessions)"]
  R -->|"BACKEND_ROOT resolves to support-agent/ or /"| F["exception escapes, ready still set"]
  F --> E["server_status empty, agent has no tools"]
  E --> H["/health/ready reports ready"]
```

<!-- Text fallback: On start-up the lifespan calls McpManager.start, which reads servers.json from BACKEND_ROOT. Because app/config.py computes BACKEND_ROOT as parents[2] (support-agent/ locally, / in Docker), the file is very likely not found; the exception escapes, ready is still set, no servers are registered, the agent runs with no tools, and /health/ready still says ready. This path is from static reading and must be confirmed by running the app. -->
