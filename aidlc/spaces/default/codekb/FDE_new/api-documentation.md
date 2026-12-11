# API Documentation

The written contract is `support-agent/docs/api-contract.md`. Request and response models are in `support-agent/backend/app/schemas.py`.

## REST and SSE (22 routes)

| Group | Routes | Access |
|---|---|---|
| Health | `GET /health/live`, `GET /health/ready` | public |
| Chat | `GET /api/llm`, `GET /api/customers`, `POST /api/chat/start`, `POST /api/chat/stream` | public |
| Operator status | `GET /api/operator/status` | public |
| Database viewer | `GET /api/db`, `GET /api/db/{name}` | operator |
| Tools | `GET /api/tools`, `POST /api/call`, `GET /api/audit`, `GET /api/refunds`, `GET /api/escalations`, `GET /api/outbox`, `GET /api/lost-reports`, `GET /api/gateway`, `POST /api/gateway` | operator |
| Admin and demos | `POST /api/reset`, `POST /api/race`, `POST /api/gateway-demo`, `POST /api/scenarios/run` | operator |

- Operator routes answer 404 when operator mode is off, and 401 without a valid Bearer token (`app/operator_auth.py`).
- `infra/nginx.conf:13-24` blocks the 14 operator paths; `infra/nginx.local.conf` forwards all.

## SSE events

`start`, `stage`, `triage`, `thinking`, `tool_start`, `tool_end`, `llm_error`, `check`, `revise`, `reply`, `error`, with `: keep-alive` comments. The client types are in `frontend/src/types/api.ts:62-103`.

## MCP tools (17)

| Server | Tools |
|---|---|
| orders | `verify_customer`, `get_order_status`, `list_customer_orders`, `cancel_order` |
| payments | `check_refund_eligibility`, `issue_refund`, `get_refund_status`, `issue_store_credit` |
| shipping | `track_shipment`, `get_delivery_estimate`, `report_lost_package` |
| tickets | `create_escalation`, `get_ticket_status`, `add_ticket_note`, `send_customer_email` |
| knowledge | `search_policy`, `list_policy_documents` |

- Tools return `success` plus data, or a `code` and `message`.
- `agent/mcp_tools.py` hides `customer_email`, `idempotency_key` and `verify_customer` from the model and adds identity on the server side.
- Changing any tool input or output needs the person's approval (team rule). A folder change should not touch them.

## Command-line entry points

Run from `backend/`: `agent/chat.py`, `agent/check_llm.py`, `db/init_db.py`, `db/seed.py`, `db/apply_migrations.py`, `rag/ingest.py` (`--sync`), `rag/eval_retrieval.py`. These file paths are named in scripts, Compose, tests and documents, so they are part of the surface a move changes.
