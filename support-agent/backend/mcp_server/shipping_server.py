"""Shipping MCP server (3 tools): track_shipment, get_delivery_estimate,
report_lost_package. Carrier data lives in the shipments table (our mock carrier)."""

from datetime import date

from mcp.server.fastmcp import FastMCP

from mcp_server import policy
from mcp_server.common import ToolError, clean_email, clean_text, iso, ok, run_tool

mcp = FastMCP("shipping")


def _latest_shipment(cur, order_id):
    cur.execute(
        "SELECT carrier, tracking_no, last_event, eta FROM shipments"
        " WHERE order_id = %s ORDER BY shipment_id DESC LIMIT 1",
        (order_id,),
    )
    return cur.fetchone()


@mcp.tool()
def track_shipment(order_id: str, customer_email: str) -> dict:
    """Carrier, tracking number, latest event and ETA for an order, plus a 'delayed' flag."""

    def work(cur):
        email = clean_email(customer_email)
        order = policy.require_order(cur, order_id, email)
        ship = _latest_shipment(cur, order_id)
        if not ship:
            raise ToolError("NOT_SHIPPED", f"Order is {order['status']} and has no shipment yet.")
        return ok(
            order_status=order["status"],
            carrier=ship["carrier"],
            tracking_no=ship["tracking_no"],
            last_event=ship["last_event"],
            eta=iso(ship["eta"]),
            delayed=policy.shipment_is_delayed(ship["eta"], order["status"]),
        )

    return run_tool("track_shipment", customer_email, order_id, {"order_id": order_id}, work)


@mcp.tool()
def get_delivery_estimate(order_id: str, customer_email: str) -> dict:
    """When will it arrive? Says so if it is already delivered, cancelled, not shipped yet,
    or running late (with how many days late)."""

    def work(cur):
        email = clean_email(customer_email)
        order = policy.require_order(cur, order_id, email)
        if order["status"] == "delivered":
            return ok(
                delivered=True,
                delivered_at=iso(order["delivered_at"]),
                message="This order was already delivered.",
            )
        if order["status"] == "cancelled":
            raise ToolError("ORDER_CANCELLED", "This order was cancelled, so nothing will arrive.")
        ship = _latest_shipment(cur, order_id)
        if not ship or ship["eta"] is None:
            return ok(delivered=False, eta=None, message="No delivery estimate is available yet.")
        late = (date.today() - ship["eta"]).days
        delayed = policy.shipment_is_delayed(ship["eta"], order["status"])
        return ok(
            delivered=False,
            eta=iso(ship["eta"]),
            delayed=delayed,
            days_late=max(late, 0) if delayed else 0,
            last_event=ship["last_event"],
        )

    return run_tool("get_delivery_estimate", customer_email, order_id, {"order_id": order_id}, work)


@mcp.tool()
def report_lost_package(order_id: str, customer_email: str, details: str) -> dict:
    """Report a package as lost. Only accepted when the shipment is clearly overdue
    (3+ days past ETA) or the carrier reported a problem. An accepted report unlocks
    a refund even though the order was never 'delivered'. Does not refund by itself."""

    def work(cur):
        email = clean_email(customer_email)
        note = clean_text(details, "details", 1000)
        order = policy.require_order(cur, order_id, email, lock=True)
        ship = _latest_shipment(cur, order_id)
        reason = policy.lost_package_reason(
            ship["eta"] if ship else None, ship["last_event"] if ship else None, order["status"]
        )
        if not reason:
            raise ToolError(
                "PACKAGE_NOT_OVERDUE",
                "This shipment is not overdue yet, so it cannot be reported lost.",
            )
        cur.execute(
            "SELECT report_id FROM lost_reports WHERE order_id = %s AND status = 'open'",
            (order_id,),
        )
        prev = cur.fetchone()
        if prev:
            return ok(duplicate=True, report_id=prev["report_id"], reason=reason)
        cur.execute(
            "INSERT INTO lost_reports (order_id, details, reason) VALUES (%s, %s, %s)"
            " RETURNING report_id",
            (order_id, note, reason),
        )
        return ok(
            report_id=cur.fetchone()["report_id"],
            reason=reason,
            next_step="Offer a refund with issue_refund, or create_escalation if it is "
            "above the auto-refund limit.",
        )

    return run_tool(
        "report_lost_package",
        customer_email,
        order_id,
        {"order_id": order_id, "details": details},
        work,
    )


if __name__ == "__main__":
    mcp.run()
