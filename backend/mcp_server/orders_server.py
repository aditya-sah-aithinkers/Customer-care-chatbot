"""Orders MCP server (4 tools): verify_customer, get_order_status,
list_customer_orders, cancel_order."""

from mcp.server.fastmcp import FastMCP

from mcp_server import policy
from mcp_server import refund_service as refunds
from mcp_server.common import ToolError, clean_email, clean_text, iso, money, ok, run_tool

mcp = FastMCP("orders")


@mcp.tool()
def verify_customer(customer_email: str, order_id: str) -> dict:
    """Check that an order belongs to this customer. Call this first.
    A wrong customer and a non-existent order give the identical ORDER_NOT_FOUND answer."""

    def work(cur):
        email = clean_email(customer_email)
        order = policy.require_order(cur, order_id, email)
        return ok(
            verified=True,
            order_id=order["order_id"],
            customer_name=order["customer_name"],
            order_status=order["status"],
        )

    return run_tool("verify_customer", customer_email, order_id, {"order_id": order_id}, work)


@mcp.tool()
def get_order_status(order_id: str, customer_email: str) -> dict:
    """Full picture of one order: status, items, payment, shipment, and how much
    has already been refunded or credited. Only works for the order's owner."""

    def work(cur):
        email = clean_email(customer_email)
        order = policy.require_order(cur, order_id, email)
        cur.execute(
            "SELECT p.name, i.qty, i.unit_price, p.returnable FROM order_items i"
            " JOIN products p USING (product_id) WHERE i.order_id = %s ORDER BY p.name",
            (order_id,),
        )
        items = [
            {
                "name": r["name"],
                "qty": r["qty"],
                "unit_price": money(r["unit_price"]),
                "final_sale": r["returnable"] is False,
            }
            for r in cur.fetchall()
        ]
        cur.execute("SELECT amount, method, paid_at FROM payments WHERE order_id = %s", (order_id,))
        pay = cur.fetchone()
        cur.execute(
            "SELECT carrier, tracking_no, last_event, eta FROM shipments"
            " WHERE order_id = %s ORDER BY shipment_id DESC LIMIT 1",
            (order_id,),
        )
        ship = cur.fetchone()
        refunded, credited, remaining = refunds.amounts(cur, order_id, order["total"])
        # each earlier refund with its own status, so "already refunded" (completed) can be
        # told apart from "being processed" (pending) and "declined" (failed)
        cur.execute(
            "SELECT refund_id, amount, status, created_at FROM refunds"
            " WHERE order_id = %s ORDER BY refund_id",
            (order_id,),
        )
        past_refunds = [
            {
                "refund_id": r["refund_id"],
                "amount": money(r["amount"]),
                "status": r["status"],
                "created_at": iso(r["created_at"]),
            }
            for r in cur.fetchall()
        ]
        return ok(
            order_id=order_id,
            status=order["status"],
            total=money(order["total"]),
            placed_at=iso(order["placed_at"]),
            delivered_at=iso(order["delivered_at"]),
            items=items,
            payment=None if not pay else {"amount": money(pay["amount"]), "method": pay["method"]},
            shipment=None
            if not ship
            else {
                "carrier": ship["carrier"],
                "tracking_no": ship["tracking_no"],
                "last_event": ship["last_event"],
                "eta": iso(ship["eta"]),
            },
            refunded=money(refunded),
            store_credit=money(credited),
            remaining_refundable=money(remaining),
            refunds=past_refunds,
        )

    return run_tool("get_order_status", customer_email, order_id, {"order_id": order_id}, work)


@mcp.tool()
def list_customer_orders(customer_email: str, proof_order_id: str, limit: int = 10) -> dict:
    """List a customer's recent orders. To prove identity the customer must also give
    one order ID that belongs to them (proof_order_id)."""

    def work(cur):
        email = clean_email(customer_email)
        order = policy.require_order(cur, proof_order_id, email)
        n = max(1, min(int(limit), 25))
        cur.execute(
            "SELECT order_id, status, total, placed_at FROM orders"
            " WHERE customer_id = %s ORDER BY placed_at DESC LIMIT %s",
            (order["customer_id"], n),
        )
        rows = [
            {
                "order_id": r["order_id"],
                "status": r["status"],
                "total": money(r["total"]),
                "placed_at": iso(r["placed_at"]),
            }
            for r in cur.fetchall()
        ]
        return ok(count=len(rows), orders=rows)

    return run_tool(
        "list_customer_orders",
        customer_email,
        proof_order_id,
        {"proof_order_id": proof_order_id, "limit": limit},
        work,
    )


@mcp.tool()
def cancel_order(order_id: str, customer_email: str, reason: str) -> dict:
    """Cancel an order that is still 'processing' and refund it in full.
    Shipped or delivered orders cannot be cancelled (use the return process)."""
    key = f"cancel-{order_id}"

    def work(cur):
        email = clean_email(customer_email)
        why = clean_text(reason, "reason", 500)
        order = policy.require_order(cur, order_id, email, lock=True)
        if order["status"] == "cancelled":
            prev = refunds.find_existing(cur, key)
            if prev:
                return ok(
                    duplicate=True,
                    order_id=order_id,
                    cancelled=True,
                    refund_id=prev["refund_id"],
                    status=prev["status"],
                    refunded=money(prev["amount"]),
                )
            raise ToolError("ALREADY_CANCELLED", "This order is already cancelled.")
        if order["status"] != "processing":
            raise ToolError(
                "NOT_CANCELLABLE", f"Order is {order['status']} and can no longer be cancelled."
            )
        cur.execute("UPDATE orders SET status = 'cancelled' WHERE order_id = %s", (order_id,))
        rid = refunds.insert_pending(cur, order_id, order["total"], f"Cancelled: {why}", key)
        return ok(
            order_id=order_id,
            cancelled=True,
            refund_id=rid,
            status="pending",
            refunded=money(order["total"]),
        )

    result = run_tool(
        "cancel_order", customer_email, order_id, {"order_id": order_id, "reason": reason}, work
    )
    if not result["success"]:
        return result
    settled = refunds.settle(result["refund_id"], customer_email, order_id)
    settled["cancelled"] = True
    if result.get("duplicate"):
        settled["duplicate"] = True
    if settled.get("success") is False:
        settled["message"] = "Order cancelled, but the refund failed. Escalate to a human."
    return settled


if __name__ == "__main__":
    mcp.run()
