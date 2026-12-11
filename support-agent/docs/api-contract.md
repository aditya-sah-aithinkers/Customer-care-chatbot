# API & SSE Contract

Base URL in dev: `http://127.0.0.1:8000` (proxied by Vite `frontend/vite.config.ts` from `/api` and `/health`).

## Route index

Every registered route (checked by `backend/tests/repo/test_docs.py`). Access: **public** routes are
open; **operator** routes answer 404 unless `OPERATOR_MODE=on`, then 401 without a valid
`Authorization: Bearer <OPERATOR_TOKEN>` (see Operator mode). Unhandled errors use
`{ "detail": ... }`. The API docs (`/docs`, `/redoc`, `/openapi.json`) exist only with operator mode on.

| Route | Access | Request | Response | Errors |
|---|---|---|---|---|
| `GET /health/live` | public | - | `{ status: "ok" }` | - |
| `GET /health/ready` | public | - | readiness body (Health) | 503 not ready |
| `GET /api/llm` | public | - | provider and server status | - |
| `GET /api/customers` | public | - | `Customer[]` | 500 |
| `POST /api/chat/start` | public | `{ email }` | `{ session_id, email }` | 400 unknown demo customer, 503 reset running |
| `POST /api/chat/stream` | public | `{ session_id, message }` | SSE events | 400 empty, 404 `SESSION_NOT_FOUND`, 503 |
| `GET /api/operator/status` | public | optional Bearer header | `{ enabled, authorized? }` | never 401 |
| `GET /api/db` | operator | - | table list | 404, 401 |
| `GET /api/db/{name}` | operator | `q`, `scope`, `changed`, `limit` | table rows | 404, 401 |
| `POST /api/reset` | operator | - | reset report | 404, 401, 500 failing step |
| `GET /api/tools` | operator | - | MCP tools per server | 404, 401 |
| `POST /api/call` | operator | `{ server, tool, arguments }` | tool result | 404, 401 |
| `GET /api/gateway` | operator | - | mock gateway mode | 404, 401 |
| `POST /api/gateway` | operator | `{ mode }`: `ok`, `reject`, `timeout_after`, `timeout_before` | new gateway mode | 404, 401 |
| `POST /api/gateway-demo` | operator | - | demo report | 404, 401 |
| `POST /api/race` | operator | - | race report | 404, 401 |
| `POST /api/scenarios/run` | operator | - (resets first) | scenario report | 404, 401 |
| `GET /api/audit` | operator | - | audit rows | 404, 401 |
| `GET /api/refunds` | operator | - | refund rows | 404, 401 |
| `GET /api/escalations` | operator | - | escalation rows | 404, 401 |
| `GET /api/outbox` | operator | - | outbox rows | 404, 401 |
| `GET /api/lost-reports` | operator | - | lost-parcel reports | 404, 401 |

Exact shapes for the chat, health, operator and admin routes follow below; the inspector and
demo routes return lists of database rows and are for operators only.

## Health
- `GET /health/live` -> `{ "status": "ok" }`
- `GET /health/ready` -> HTTP 200 when the database answers and every configured MCP server is up, otherwise HTTP 503. Both use the same body:
  `{ "status": "ready" | "not_ready", "ready": boolean, "database": "up" | "down", "servers": Record<string, "up" | "down">, "missing": string[] }`
  - `missing` names every configured server that is not up (empty when ready).
  - `servers` is empty when the MCP manager has not started or `servers.json` is missing; that is not ready.
  - The database probe times out after 1.5 s (counted as `"down"`), so the answer comes within 2 s.
  - The body never contains connection strings or environment values. A database failure is never the generic `{ detail }` error shape.
  - The backend container's health check calls this endpoint (`docker compose up --wait` waits for 200).

## Chat & Customers
- `GET /api/llm` -> `{ ok, provider?, model?, fallbacks?, error?, servers, agents? }`
- `GET /api/customers` -> `Customer[]` (`{ email, name, orders: [{ order_id, status, total }] }`)
- `POST /api/chat/start` body `{ email }` -> `{ session_id, email }`
- `POST /api/chat/stream` body `{ session_id, message }` -> `text/event-stream` SSE events:
  - `start`: `{ type: "start" }`
  - `stage`: `{ type: "stage", agent: "triage" | "policy" | "checker" }`
  - `triage`: `{ type: "triage", intent, order_id, urgency, summary, ok, source }`
  - `thinking`: `{ type: "thinking", step }`
  - `tool_start`: `{ type: "tool_start", id, tool, server, arguments }`
  - `tool_end`: `{ type: "tool_end", id, tool, server, arguments, result, elapsed_ms }`
  - `check`: `{ type: "check", stage, approved, problems, usable? }`
  - `revise`: `{ type: "revise", problems }`
  - `llm_error`: `{ type: "llm_error", message }`
  - `reply`: `{ type: "reply", text, stopped, steps, error, revised, model, elapsed_ms }`
  - `error`: `{ type: "error", message }`
  - Errors returned before streaming starts (plain JSON, no SSE):
    - HTTP 404 `{ "detail": { "code": "SESSION_NOT_FOUND", "message": "This conversation has ended. Start a new one." } }` when the session id is unknown, its last turn is more than 24 hours old, or its stored turns belong to more than one customer. The body is identical in every case and never says which; the frontend starts a new session on this code.
    - HTTP 503 `{ "detail": "Chat history is unavailable right now. Try again shortly." }` when the stored turns cannot be read to restore the session (for example the database is down). Nothing is kept, so a retry restores it.
    - HTTP 503 `{ "detail": "The demo data is being reset. Try again in a few seconds." }` while a reset runs (unchanged).
  - An empty message (blank after trimming) gets HTTP 400 `{ "detail": "Empty message" }` before the session is looked up.
  - A session id stays valid after a backend restart: the next message restores the session from its stored turns (`chat_turns`), with the earlier turns folded into the agent's summary.

## Operator mode
Operator endpoints (marked **operator** below) are for the person running the demo, never for customers. Their request and response shapes are unchanged; only access is controlled.

- `OPERATOR_MODE` (environment): `off` (default, also when unset) or `on`. Any other value stops the backend at start-up with a message naming `OPERATOR_MODE`.
- `OPERATOR_TOKEN` (environment only; no default, no config file, no flag): required and at least 32 characters when `OPERATOR_MODE=on`, otherwise start-up stops with a message naming `OPERATOR_TOKEN` and the 32-character rule (never the value).
- Mode `off`: every operator path answers HTTP 404 `{ "detail": "Not Found" }` for any method and any headers (a wrong method also gets 404, never 405), before routing, so nothing of the endpoint runs. The API docs (`/docs`, `/redoc`, `/openapi.json`) are turned off (404).
- Mode `on`: an operator request needs the header `Authorization: Bearer <OPERATOR_TOKEN>`. A missing header, any other scheme, or a wrong token gets HTTP 401 `{ "detail": "Operator token required." }` with the header `WWW-Authenticate: Bearer`; the body is the same whatever the reason. The token is compared in constant time. The API docs are available.
- Every refused request is logged as `component=operator event=auth_failed path=<path> reason=<missing|invalid>` and every allowed one as `component=operator event=action path=<path>`; the token and the request headers are never logged or returned.
- The 14 operator paths: `/api/reset`, `/api/call`, `/api/gateway`, `/api/gateway-demo`, `/api/race`, `/api/scenarios/run`, `/api/db`, `/api/db/{name}`, `/api/tools`, `/api/audit`, `/api/refunds`, `/api/escalations`, `/api/outbox`, `/api/lost-reports`. Every other route is public (listed in `backend/app/operator_auth.py`, checked by `backend/tests/app/test_route_inventory.py`).
- `GET /api/operator/status` (public) -> `OperatorStatus` `{ enabled: boolean, authorized?: boolean }`, always HTTP 200 (never 401):
  - no `Authorization` header: `{ "enabled": <mode is on> }` (`authorized` left out);
  - with a header: `authorized` is `true` only when the mode is on and the Bearer token is valid, otherwise `false`. No reason is given. A `false` answer is logged as `component=operator event=status_check_failed`.
- Proxy: the public nginx config (`infra/nginx.conf`, used by `docker-compose.yml`) answers 404 itself for the operator paths and never forwards them. Local operator use: `docker compose -f docker-compose.yml -f docker-compose.operator.yml up` (forwards everything through `infra/nginx.local.conf` and sets `OPERATOR_MODE=on`; the token comes from `.env`).

## Read-only DB Inspector & Demo Admin
All endpoints in this section are **operator** endpoints (see Operator mode).

- `GET /api/db` -> `{ reset_at, gateway_mode, demo_customers, tables: [{ name, label, about, total, changed }] }`
- `GET /api/db/{name}?q=&scope=demo|all&changed=false&limit=300` -> `{ table, label, about, columns, rows, total, shown, scope }`
- `POST /api/reset` -> `{ success, seed, migration, knowledge, servers, chats_ended, elapsed_ms }`
  - Same fields as before. Reset restores the shop data only (seed, then migrations) and never changes the knowledge base: `knowledge` is `"knowledge base unchanged: <n> chunks"`, or `"knowledge base unchanged (chunk count unavailable: <error>)"` when the count cannot be read (Reset still succeeds). The knowledge base is changed only by `python rag/ingest.py [--sync]` / `bash scripts/task.sh kb-sync`, never over HTTP.
  - Reset also deletes all stored chat history (every row of `chat_turns`) in its `chat_history` step, after seed and migrations; a database without that table skips the step. Every chat ends: `chats_ended` counts the sessions that were in memory, and an old session id then gets HTTP 404 `SESSION_NOT_FOUND` from `POST /api/chat/stream` (it is not restored).
  - A failing step returns HTTP 500 with the usual `{ detail }` body, `detail` = `"Reset failed at step <seed|migrations|chat_history>: <error, last 1500 characters>"`; it never contains environment values such as the database URL.
- `GET /api/tools`, `POST /api/call`, `GET /api/gateway`, `POST /api/gateway` (operator)
- `POST /api/gateway-demo`, `POST /api/race`, `POST /api/scenarios/run` (operator demos)
- `GET /api/audit`, `GET /api/refunds`, `GET /api/escalations`, `GET /api/outbox`, `GET /api/lost-reports` (operator inspector)
