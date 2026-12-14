"""Payments MCP server (4 tools): check_refund_eligibility, issue_refund,
get_refund_status, issue_store_credit."""

from decimal import Decimal

from mcp.server.fastmcp import FastMCP

from mcp_server import policy
from mcp_server import refund_service as refunds
from mcp_server.common import (
    ToolError,
    clean_email,
    clean_key,
    clean_text,
    fail,
    iso,
    money,
    ok,
    parse_amount,
    run_tool,
)

mcp = FastMCP("payments")


@mcp.tool()
def check_refund_eligibility(
    order_id: str, customer_email: str, amount: float | None = None
) -> dict:
    """Read-only: could this refund be issued automatically? Returns eligible true/false,
    the reason code if not, and how much is still refundable. Changes nothing.
    Leave amount out to check a refund of everything still refundable on the order."""

    def work(cur):
        email = clean_email(customer_email)
        order = policy.require_order(cur, order_id, email)
        if amount is None:
            _, _, remaining = refunds.amounts(cur, order_id, order["total"])
            # nothing left still gets checked, so the customer hears the real reason
            amt = remaining if remaining > 0 else Decimal("0.01")
        else:
            amt = parse_amount(amount)
        remaining, denial = refunds.refund_check(cur, order, amt)
        if denial:
            return fail(denial[0], denial[1], eligible=False, remaining_refundable=money(remaining))
        return ok(
            eligible=True,
            amount=money(amt),
            remaining_refundable=money(remaining),
            message="This refund can be issued automatically.",
        )

    return run_tool(
        "check_refund_eligibility",
        customer_email,
        order_id,
        {"order_id": order_id, "amount": amount},
        work,
    )


@mcp.tool()
def issue_refund(
    order_id: str, customer_email: str, amount: float, reason: str, idempotency_key: str
) -> dict:
    """Refund part or all of an order to the original payment method.
    Enforces ownership, return window, final-sale items, remaining balance and the
    $100 cumulative per-order auto-refund limit. Reuse the SAME idempotency_key when
    retrying the same request.
    status 'pending' means the payment provider has not confirmed yet: tell the
    customer it is processing and use get_refund_status later."""
    args = {
        "order_id": order_id,
        "amount": amount,
        "reason": reason,
        "idempotency_key": idempotency_key,
    }

    def work(cur):
        email = clean_email(customer_email)
        amt = parse_amount(amount)
        why = clean_text(reason, "reason", 500)
        key = clean_key(idempotency_key)
        order = policy.require_order(cur, order_id, email, lock=True)
        prev = refunds.check_duplicate(cur, key, order_id, amt)
        if prev:
            return ok(
                duplicate=True,
                refund_id=prev["refund_id"],
                status=prev["status"],
                order_id=order_id,
                refunded=money(prev["amount"]),
            )
        _, denial = refunds.refund_check(cur, order, amt)
        if denial:
            raise ToolError(*denial)
        rid = refunds.insert_pending(cur, order_id, amt, why, key)
        return ok(refund_id=rid, status="pending", order_id=order_id, refunded=money(amt))

    result = run_tool("issue_refund", customer_email, order_id, args, work)
    if not result["success"]:
        return result
    settled = refunds.settle(result["refund_id"], customer_email, order_id)
    if result.get("duplicate"):
        settled["duplicate"] = True
    return settled


@mcp.tool()
def get_refund_status(refund_id: int, customer_email: str) -> dict:
    """Current status of a refund: pending, completed or failed. If it is still pending,
    this also re-checks with the payment provider and may complete it."""

    def work(cur):
        email = clean_email(customer_email)
        cur.execute(
            "SELECT r.refund_id, r.order_id, r.amount, r.status, r.reason, r.created_at"
            " FROM refunds r JOIN orders o USING (order_id)"
            " JOIN customers c USING (customer_id)"
            " WHERE r.refund_id = %s AND lower(c.email) = lower(%s)",
            (refund_id, email),
        )
        row = cur.fetchone()
        if not row:
            raise ToolError("REFUND_NOT_FOUND", "No such refund for this customer.")
        return ok(
            refund_id=row["refund_id"],
            order_id=row["order_id"],
            refunded=money(row["amount"]),
            status=row["status"],
            reason=row["reason"],
            created_at=iso(row["created_at"]),
        )

    result = run_tool("get_refund_status", customer_email, None, {"refund_id": refund_id}, work)
    if result.get("success") and result.get("status") == "pending":
        return refunds.settle(result["refund_id"], customer_email, result["order_id"])
    return result


@mcp.tool()
def issue_store_credit(
    order_id: str, customer_email: str, amount: float, reason: str, idempotency_key: str
) -> dict:
    """Give store credit instead of a cash refund. Same rules as a refund, and the credit
    counts against the order's refundable balance."""
    args = {
        "order_id": order_id,
        "amount": amount,
        "reason": reason,
        "idempotency_key": idempotency_key,
    }

    def work(cur):
        email = clean_email(customer_email)
        amt = parse_amount(amount)
        why = clean_text(reason, "reason", 500)
        key = clean_key(idempotency_key)
        order = policy.require_order(cur, order_id, email, lock=True)
        cur.execute(
            "SELECT credit_id, order_id, amount FROM store_credits WHERE idempotency_key = %s",
            (key,),
        )
        prev = cur.fetchone()
        if prev:
            if prev["order_id"] != order_id or prev["amount"] != amt:
                raise ToolError(
                    "IDEMPOTENCY_KEY_MISMATCH",
                    "This idempotency key was already used for a different request.",
                )
            return ok(duplicate=True, credit_id=prev["credit_id"], credit=money(prev["amount"]))
        remaining, denial = refunds.refund_check(cur, order, amt)
        if denial:
            raise ToolError(*denial)
        cur.execute(
            "INSERT INTO store_credits (order_id, customer_id, amount, reason, idempotency_key)"
            " VALUES (%s, %s, %s, %s, %s) RETURNING credit_id",
            (order_id, order["customer_id"], amt, why, key),
        )
        return ok(
            credit_id=cur.fetchone()["credit_id"],
            credit=money(amt),
            remaining_refundable=money(remaining - amt),
        )

    return run_tool("issue_store_credit", customer_email, order_id, args, work)


if __name__ == "__main__":
    mcp.run()
