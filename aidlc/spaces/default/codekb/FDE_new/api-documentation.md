# API Documentation

The written contract is `support-agent/docs/api-contract.md`. Request and response models are in `support-agent/backend/app/schemas.py`.

## REST and SSE (23 route decorators)

| Group | Routes | Access |
|---|---|---|
| Health | `GET /health/live`, `GET /health/ready` | public |
| Chat | `GET /api/llm`, `GET /api/customers`, `POST /api/chat/start`, `POST /api/chat/stream` | public |
| Operator status | `GET /api/operator/status` | public |
| Database viewer | `GET /api/db`, `GET /api/db/{name}` | operator |
| Tools | `GET /api/tools`, `POST /api/call`, `GET /api/audit`, `GET /api/refunds`, `GET /api/escalations`, `GET /api/outbox`, `GET /api/lost-reports`, `GET /api/gateway`, `POST /api/gateway` | operator |
| Admin and demos | `POST /api/reset`, `POST /api/race`, `POST /api/gateway-demo`, `POST /api/scenarios/run` | operator |

- Operator routes answer 404 when operator mode is off, and 401 without a valid Bearer token (`app/operator_auth.py`).
- `infra/nginx.conf:13-24` blocks the operator paths; `infra/nginx.local.conf` forwards all.

## SSE events

The stream carries stage, triage, tool, check, revise, reply and error events with keep-alive comments. Client types are in `frontend/src/types/api.ts`.

## MCP tools (17)

| Server | Tools |
|---|---|
| orders | `verify_customer`, `get_order_status`, `list_customer_orders`, `cancel_order` |
| payments | `check_refund_eligibility`, `issue_refund`, `get_refund_status`, `issue_store_credit` |
| shipping | `track_shipment`, `get_delivery_estimate`, `report_lost_package` |
| tickets | `create_escalation`, `get_ticket_status`, `add_ticket_note`, `send_customer_email` |
| knowledge | `search_policy`, `list_policy_documents` |

- Tools return `success` plus data, or a `code` and `message`.
- `agent/mcp_tools.py` hides identity and idempotency arguments from the model and adds them on the server side.
- Changing any tool input or output needs the person's approval (team rule).

## Command-line entry points

Run from `backend/` with `python -m`: `agent.chat`, `agent.check_llm`, `db.init_db`, `db.seed`, `db.apply_migrations`, `rag.ingest` (`--sync`), `rag.eval_retrieval`.

From the repository root: `bash support-agent/scripts/{task.sh,check.sh,verify.sh}`. These three paths change with the move.
