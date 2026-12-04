# API Documentation

The documented contract is `support-agent/docs/api-contract.md`. This file records what the code actually exposes. No endpoint has authentication or rate limiting. CORS allows origins from `CORS_ORIGINS` (default localhost:5173, 127.0.0.1:5173, localhost:3000) with credentials.

## HTTP API (FastAPI, `support-agent/backend/app/api/`)

### Health (`health.py`)

| Method | Path | Response | Notes |
|---|---|---|---|
| GET | /health/live | `{status: "ok"}` | Used by the Docker HEALTHCHECK |
| GET | /health/ready | `{status: "ready" or "degraded", database: "up", servers}`; 503 if DB unreachable | Counts only servers marked `down`; an empty server map reports `ready` |

### Chat (`chat.py`)

| Method | Path | Request | Response |
|---|---|---|---|
| GET | /api/llm | - | `{ok, provider, model, fallbacks, servers, agents:{triage, checker}}` or `{ok: false, error, servers}` |
| GET | /api/customers | - | `[{email, name, orders:[{order_id, status, total}]}]` for the 6 demo customers, max 6 orders each |
| POST | /api/chat/start | `ChatStart {email}` | `{session_id, email}`; 400 unknown demo customer; 503 while resetting |
| POST | /api/chat/stream | `ChatMessage {session_id, message}` (message trimmed to 2000 chars) | `text/event-stream`; 404 expired session; 400 empty; 503 resetting |

SSE events (one JSON object per `data:` line; `: keep-alive` comment every 15 s):

| type | fields |
|---|---|
| start | - |
| stage | agent: triage, policy, checker |
| triage | intent, order_id, urgency, summary, ok, source |
| thinking | step |
| tool_start | id, tool, server, arguments |
| tool_end | id, tool, server, arguments, result, elapsed_ms |
| llm_error | message |
| check | stage (code or model), approved, problems, usable |
| revise | problems |
| reply | text, stopped (final, off_topic, max_steps, llm_error, checker_rejected), steps, error, revised, model, elapsed_ms |
| error | message |

Contract drift: for `search_policy`, `tool_end.result.results[]` items carry `rank, source, heading, text, similarity, matched_by`; the frontend type `KnowledgePassage` expects `content` and `score`.

### Database viewer (`db_viewer.py`)

| Method | Path | Query | Response |
|---|---|---|---|
| GET | /api/db | - | `{reset_at, gateway_mode, demo_customers, tables:[{name, label, about, total, changed}]}` |
| GET | /api/db/{name} | `q`, `scope` (demo or all), `changed` (bool), `limit` (1-1000, default 300) | `{table, label, about, columns, rows, total, shown, scope}`; 404 for names outside the 13 whitelisted views |

`q` is bound as a parameter (`ILIKE`); table SQL comes only from the `DB_TABLES` whitelist.

### Tool console (`tools.py`)

| Method | Path | Notes |
|---|---|---|
| GET | /api/tools | Tools grouped by MCP server with input schemas |
| POST | /api/call | `CallRequest {server, tool, arguments}`: calls any MCP tool with caller-supplied arguments, including `customer_email` |
| GET | /api/audit | `limit` 1-500 |
| GET | /api/refunds, /api/escalations, /api/outbox, /api/lost-reports | Full table dumps, newest first |
| GET | /api/gateway | `{mode}` |
| POST | /api/gateway | `GatewayRequest {mode}`: ok, reject, timeout_after, timeout_before |

### Demo admin (`admin.py`)

| Method | Path | Notes |
|---|---|---|
| POST | /api/reset | Runs `db/seed.py`, `db/apply_migrations.py`, `rag/ingest.py` as subprocesses, restarts MCP servers, clears chats. 409 while busy, 500 with script output on failure |
| POST | /api/race | Two concurrent 20.00 refunds on E1007 (omar) |
| POST | /api/gateway-demo | Finds a fresh delivered order, sets gateway `timeout_after`, refunds, resets `ok`, settles |
| POST | /api/scenarios/run | Calls `/api/reset` logic, then runs 15 scripted tool scenarios with expected outcomes |

Endpoints present in code but not listed in api-contract.md: `/api/audit`, `/api/refunds`, `/api/escalations`, `/api/outbox`, `/api/lost-reports`, `/api/race`, `/api/gateway-demo`, `/api/scenarios/run`.

## MCP Tools (stdio, `support-agent/backend/mcp_server/`)

All tools return `{success: true, ...}` or `{success: false, code, message}`. Every call writes an `audit_log` row. Order-scoped tools return the same `ORDER_NOT_FOUND` for "wrong customer" and "no such order".

| Server | Tool | Key inputs | Notable codes |
|---|---|---|---|
| orders | verify_customer | customer_email, order_id | ORDER_NOT_FOUND (hidden from the model) |
| orders | get_order_status | order_id, customer_email | returns items, payment, shipment, refunded, store_credit, remaining_refundable, refunds[] |
| orders | list_customer_orders | customer_email, proof_order_id, limit (1-25) | needs a proof order |
| orders | cancel_order | order_id, customer_email, reason | ALREADY_CANCELLED, NOT_CANCELLABLE; refunds in full |
| payments | check_refund_eligibility | order_id, customer_email, amount? | NOT_DELIVERED, WINDOW_EXPIRED, NOT_RETURNABLE, EXCEEDS_BALANCE, NEEDS_HUMAN |
| payments | issue_refund | order_id, customer_email, amount, reason, idempotency_key | same as above + IDEMPOTENCY_KEY_MISMATCH, PAYMENT_DECLINED, CONFLICT |
| payments | get_refund_status | refund_id, customer_email | REFUND_NOT_FOUND; settles pending refunds |
| payments | issue_store_credit | order_id, customer_email, amount, reason, idempotency_key | counts against remaining balance |
| shipping | track_shipment | order_id, customer_email | NOT_SHIPPED; `delayed` flag |
| shipping | get_delivery_estimate | order_id, customer_email | ORDER_CANCELLED; days_late |
| shipping | report_lost_package | order_id, customer_email, details | PACKAGE_NOT_OVERDUE; unlocks refund for undelivered orders |
| tickets | create_escalation | customer_email, summary, priority, order_id? | TOO_MANY_OPEN (3), INVALID_INPUT |
| tickets | get_ticket_status | escalation_id, customer_email | TICKET_NOT_FOUND |
| tickets | add_ticket_note | escalation_id, customer_email, note | TICKET_CLOSED |
| tickets | send_customer_email | customer_email, subject, body, order_id? | RECIPIENT_NOT_ALLOWED, RATE_LIMITED (5 per hour) |
| knowledge | search_policy | query (max 500 chars), top_k (clamped 3-8) | KNOWLEDGE_BASE_EMPTY; returns status, confident, best_similarity, results[] |
| knowledge | list_policy_documents | - | KNOWLEDGE_BASE_EMPTY |

Model-facing view (agent/mcp_tools.py): `customer_email` and `idempotency_key` are removed from schemas and descriptions; `verify_customer` is hidden; the session email and a SHA-256 derived key are injected on every call.

## Outbound API

- OpenAI-compatible `POST {base_url}/chat/completions` via the `openai` SDK (agent/llm.py), with pacing (`LLM_MIN_INTERVAL`), 429/5xx retries, fallback models and per-turn call counting. Ollama warm-up also calls the native `/api/generate`.

## CLI Interfaces

| Command (from backend/) | Purpose |
|---|---|
| `python agent/chat.py --email <demo email> [--triage ...] [--checker ...] [--quiet]` | Terminal chat with live step trace |
| `python agent/check_llm.py [--list-models]` | Verify the configured model can call tools |
| `python db/seed.py [--no-schema]` | Recreate schema and deterministic seed data (E1001-E1014 edge cases) |
| `python db/apply_migrations.py` | Apply migrations 002-005 |
| `python rag/ingest.py [--rebuild]` | Embed changed policy files; deletes chunks of removed files |
| `python rag/eval_retrieval.py [--top-k] [--min-hit] [--verbose]` | Retrieval quality gate (hit@k, MRR, threshold suggestion) |
