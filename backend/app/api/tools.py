"""MCP tool console, audit log, and mock payment gateway endpoints."""

import logging

from fastapi import APIRouter, Depends

from app.dependencies import db_connect, manager
from app.operator_auth import require_operator
from app.schemas import CallRequest, GatewayRequest
from app.services.mcp_manager import call_mcp_tool

# Operator only (u5, FR8.1): 404 with operator mode off, 401 without the token.
router = APIRouter(prefix="/api", tags=["tools"], dependencies=[Depends(require_operator)])
log = logging.getLogger(__name__)


@router.get("/tools")
async def get_tools():
    grouped = {}
    for name, status in manager.server_status.items():
        entry = {"status": status, "tools": []}
        session = manager.sessions.get(name)
        if session:
            try:
                listing = await session.list_tools()
                entry["tools"] = [
                    {
                        "name": tool.name,
                        "description": tool.description or "",
                        "inputSchema": tool.inputSchema,
                    }
                    for tool in listing.tools
                ]
            except Exception as exc:  # shown down, as before, and now logged (BR4.1)
                log.warning(
                    "component=tool_console event=list_tools_failed server=%s error=%s: %s",
                    name,
                    type(exc).__name__,
                    exc,
                )
                entry["status"] = "down"
        grouped[name] = entry
    return grouped


@router.post("/call")
async def call(request: CallRequest):
    return await call_mcp_tool(manager, request.server, request.tool, request.arguments)


@router.get("/audit")
async def audit(limit: int = 100):
    limit = max(1, min(limit, 500))
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT audit_id, tool, customer_email, order_id, args, outcome, detail, created_at "
            "FROM audit_log ORDER BY audit_id DESC LIMIT %s",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


@router.get("/refunds")
async def refunds():
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT refund_id, order_id, amount, reason, idempotency_key, status, "
            "gateway_ref, created_at, updated_at FROM refunds ORDER BY refund_id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


@router.get("/escalations")
async def escalations():
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT escalation_id, order_id, customer_email, summary, priority, status, created_at "
            "FROM escalations ORDER BY escalation_id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


@router.get("/outbox")
async def outbox():
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT email_id, to_email, subject, body, order_id, status, created_at "
            "FROM outbox_emails ORDER BY email_id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


@router.get("/lost-reports")
async def lost_reports():
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT report_id, order_id, details, reason, status, created_at "
            "FROM lost_reports ORDER BY report_id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


@router.get("/gateway")
async def gateway_get():
    with db_connect() as conn:
        row = conn.execute("SELECT mode FROM gateway_settings WHERE id = 1").fetchone()
    return {"mode": row["mode"] if row else "ok"}


@router.post("/gateway")
async def gateway_set(request: GatewayRequest):
    modes = ("ok", "reject", "timeout_after", "timeout_before")
    if request.mode not in modes:
        return {"success": False, "code": "INVALID_MODE", "allowed": list(modes)}
    with db_connect() as conn:
        conn.execute(
            "INSERT INTO gateway_settings (id, mode) VALUES (1, %s) "
            "ON CONFLICT (id) DO UPDATE SET mode = EXCLUDED.mode",
            (request.mode,),
        )
        conn.commit()
    return {"success": True, "mode": request.mode}
