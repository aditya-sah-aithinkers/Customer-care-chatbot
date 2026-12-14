"""Demo endpoints: the concurrent refund race and the payment-gateway timeout demo."""

import asyncio
import uuid

from fastapi import APIRouter, Depends

from app.api.tools import gateway_set
from app.dependencies import db_connect, manager
from app.operator_auth import require_operator
from app.schemas import GatewayRequest
from app.services.mcp_manager import call_mcp_tool

# Operator only (u5, FR8.1): 404 with operator mode off, 401 without the token.
router = APIRouter(prefix="/api", tags=["admin"], dependencies=[Depends(require_operator)])


@router.post("/race")
async def race():
    prefix = f"ui-race-{uuid.uuid4().hex[:12]}"
    calls = [
        call_mcp_tool(
            manager,
            "payments",
            "issue_refund",
            {
                "order_id": "E1007",
                "customer_email": "omar@example.com",
                "amount": 20.0,
                "reason": "race demo",
                "idempotency_key": f"{prefix}-a",
            },
        ),
        call_mcp_tool(
            manager,
            "payments",
            "issue_refund",
            {
                "order_id": "E1007",
                "customer_email": "omar@example.com",
                "amount": 20.0,
                "reason": "race demo",
                "idempotency_key": f"{prefix}-b",
            },
        ),
    ]
    return await asyncio.gather(*calls)


@router.post("/gateway-demo")
async def gateway_demo():
    with db_connect() as conn:
        row = conn.execute(
            """
            SELECT o.order_id, o.total, c.email
            FROM orders o
            JOIN customers c USING (customer_id)
            WHERE o.status = 'delivered'
              AND o.delivered_at IS NOT NULL
              AND o.delivered_at >= now() - interval '25 days'
              AND o.total <= 90
              AND NOT EXISTS (
                  SELECT 1 FROM refunds r
                  WHERE r.order_id = o.order_id AND r.status IN ('pending', 'completed')
              )
              AND NOT EXISTS (SELECT 1 FROM store_credits s WHERE s.order_id = o.order_id)
              AND NOT EXISTS (
                  SELECT 1 FROM order_items i JOIN products p USING (product_id)
                  WHERE i.order_id = o.order_id AND p.returnable = false
              )
            ORDER BY o.delivered_at DESC
            LIMIT 1
            """
        ).fetchone()
    if not row:
        return {
            "success": False,
            "code": "NO_FRESH_ORDER",
            "message": "No suitable delivered order was found",
        }

    key = f"ui-gateway-{uuid.uuid4().hex}"
    set_timeout = await gateway_set(GatewayRequest(mode="timeout_after"))
    pending = await call_mcp_tool(
        manager,
        "payments",
        "issue_refund",
        {
            "order_id": row["order_id"],
            "customer_email": row["email"],
            "amount": float(row["total"]),
            "reason": "gateway timeout demo",
            "idempotency_key": key,
        },
    )
    set_ok = await gateway_set(GatewayRequest(mode="ok"))
    refund_id = pending["result"].get("refund_id")
    completed = (
        await call_mcp_tool(
            manager,
            "payments",
            "get_refund_status",
            {"refund_id": refund_id, "customer_email": row["email"]},
        )
        if refund_id is not None
        else {"result": {"success": False, "code": "NO_REFUND_ID"}, "elapsed_ms": 0}
    )
    return {
        "order": {"order_id": row["order_id"], "email": row["email"], "total": str(row["total"])},
        "set_timeout": set_timeout,
        "pending": pending,
        "set_ok": set_ok,
        "completed": completed,
    }
