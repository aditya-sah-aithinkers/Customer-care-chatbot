# API & SSE Contract

Base URL in dev: `http://127.0.0.1:8000` (proxied by Vite `frontend/vite.config.ts` from `/api` and `/health`).

## Health
- `GET /health/live` -> `{ "status": "ok" }`
- `GET /health/ready` -> `{ "status": "ready" | "degraded", "database": "up", "servers": Record<string, string> }`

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

## Read-only DB Inspector & Demo Admin
- `GET /api/db` -> `{ reset_at, gateway_mode, demo_customers, tables: [{ name, label, about, total, changed }] }`
- `GET /api/db/{name}?q=&scope=demo|all&changed=false&limit=300` -> `{ table, label, about, columns, rows, total, shown, scope }`
- `POST /api/reset` -> `{ success, seed, migration, knowledge, servers, chats_ended, elapsed_ms }`
- `GET /api/tools`, `POST /api/call`, `GET /api/gateway`, `POST /api/gateway`
