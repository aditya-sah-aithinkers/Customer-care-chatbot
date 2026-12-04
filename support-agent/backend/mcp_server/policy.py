"""The rulebook. One place for every business rule.

The refund rules are pure functions (no database), so they are easy to test.
The two lookup helpers at the top touch the database through a cursor you pass in.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from common import NOT_FOUND_MSG, ToolError

RETURN_WINDOW_DAYS = 30
AUTO_REFUND_LIMIT = Decimal("100.00")
LOST_AFTER_DAYS_LATE = 3


def get_order_for_customer(cur, order_id, customer_email, lock=False):
    """The order, only if it belongs to this customer. lock=True takes a row lock."""
    sql = """SELECT o.*, c.name AS customer_name
             FROM orders o
             JOIN customers c USING (customer_id)
             WHERE o.order_id = %s AND lower(c.email) = lower(%s)"""
    if lock:
        sql += " FOR UPDATE OF o"
    cur.execute(sql, (order_id, customer_email))
    return cur.fetchone()


def require_order(cur, order_id, customer_email, lock=False):
    """Same refusal for 'wrong customer' and 'no such order', so IDs can't be probed."""
    order = get_order_for_customer(cur, order_id, customer_email, lock=lock)
    if not order:
        raise ToolError("ORDER_NOT_FOUND", NOT_FOUND_MSG)
    return order


def shipment_is_delayed(eta, order_status):
    return eta is not None and eta < date.today() and order_status != "delivered"


def lost_package_reason(eta, last_event, order_status, today=None):
    """Why a shipment counts as lost/overdue, or None if it doesn't yet."""
    today = today or date.today()
    if order_status != "shipped":
        return None
    event = (last_event or "").lower()
    if "lost" in event or "exception" in event:
        return "carrier reported a problem"
    if eta is not None and (today - eta).days >= LOST_AFTER_DAYS_LATE:
        return f"{(today - eta).days} days past the estimated delivery date"
    return None


def refund_denial(
    status,
    delivered_at,
    has_non_returnable,
    remaining,
    amount,
    now=None,
    apply_limit=True,
    lost_report=False,
    already_refunded=Decimal("0"),
):
    """Return (code, message) if the refund must be refused, else None.

    Checked in this order: not delivered, window expired, final-sale item,
    more than what is left, above the cumulative auto-refund limit.
    A confirmed lost package skips the first three: the customer never got it.
    """
    now = now or datetime.now(timezone.utc)
    if not lost_report:
        if status != "delivered":
            return ("NOT_DELIVERED", f"Order is {status}, so it cannot be returned yet.")
        if delivered_at is None or now > delivered_at + timedelta(days=RETURN_WINDOW_DAYS):
            return ("WINDOW_EXPIRED",
                    f"The {RETURN_WINDOW_DAYS}-day return window has passed.")
        if has_non_returnable:
            return ("NOT_RETURNABLE", "This order contains final-sale items.")
    if amount > remaining:
        return ("EXCEEDS_BALANCE", f"Only {remaining:.2f} is left to refund on this order.")
    if apply_limit and already_refunded + amount > AUTO_REFUND_LIMIT:
        return ("NEEDS_HUMAN",
                f"Refunds above {AUTO_REFUND_LIMIT} total per order need a human. "
                "Create an escalation.")
    return None
