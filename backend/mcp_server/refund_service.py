"""Refund logic shared by the Orders server (cancel_order) and Payments server.

A refund happens in two phases so a slow or failing payment provider can never
leave us in a wrong state:

  1. reserve: inside one DB transaction, with the order row locked, check the
     rules and insert a refund row with status 'pending'. This reserves the
     money, so two simultaneous requests cannot both claim it.
  2. settle: after that commit, call the payment provider (no DB lock held).
       provider OK        -> 'completed'
       provider declines  -> 'failed'   (money is released again)
       provider times out -> stays 'pending' until get_refund_status settles it
     The provider call is idempotent by key, so retrying is always safe.
"""

import logging

from mcp_server import mock_gateway, policy
from mcp_server.common import ToolError, audit, fail, money, ok
from mcp_server.database import pool

log = logging.getLogger("support-tools")


def amounts(cur, order_id, total):
    """(refunded, credited, remaining). Pending refunds count: the money is reserved."""
    cur.execute(
        "SELECT COALESCE(SUM(amount), 0) AS s FROM refunds"
        " WHERE order_id = %s AND status IN ('pending', 'completed')",
        (order_id,),
    )
    refunded = cur.fetchone()["s"]
    cur.execute(
        "SELECT COALESCE(SUM(amount), 0) AS s FROM store_credits WHERE order_id = %s", (order_id,)
    )
    credited = cur.fetchone()["s"]
    return refunded, credited, total - refunded - credited


def find_existing(cur, key):
    cur.execute(
        "SELECT refund_id, order_id, amount, status FROM refunds WHERE idempotency_key = %s", (key,)
    )
    return cur.fetchone()


def check_duplicate(cur, key, order_id, amount):
    """Same key + same request -> the earlier refund. Same key + different request -> error."""
    prev = find_existing(cur, key)
    if prev and (prev["order_id"] != order_id or prev["amount"] != amount):
        raise ToolError(
            "IDEMPOTENCY_KEY_MISMATCH",
            "This idempotency key was already used for a different request.",
        )
    return prev


def insert_pending(cur, order_id, amount, reason, key):
    cur.execute(
        "INSERT INTO refunds (order_id, amount, reason, idempotency_key, status)"
        " VALUES (%s, %s, %s, %s, 'pending') RETURNING refund_id",
        (order_id, amount, reason, key),
    )
    return cur.fetchone()["refund_id"]


def refund_check(cur, order, amount, apply_limit=True):
    """(remaining, denial). denial is (code, message) or None."""
    order_id = order["order_id"]
    cur.execute(
        "SELECT COALESCE(bool_or(NOT p.returnable), false) AS nr"
        " FROM order_items i JOIN products p USING (product_id) WHERE i.order_id = %s",
        (order_id,),
    )
    non_returnable = cur.fetchone()["nr"]
    cur.execute("SELECT 1 FROM lost_reports WHERE order_id = %s AND status = 'open'", (order_id,))
    lost = cur.fetchone() is not None
    refunded, _, remaining = amounts(cur, order_id, order["total"])
    denial = policy.refund_denial(
        order["status"],
        order["delivered_at"],
        non_returnable,
        remaining,
        amount,
        apply_limit=apply_limit,
        lost_report=lost,
        already_refunded=refunded,
    )
    return remaining, denial


def summarize(row, note=None):
    base = {
        "refund_id": row["refund_id"],
        "order_id": row["order_id"],
        "refunded": money(row["amount"]),
        "status": row["status"],
    }
    if row["status"] == "completed":
        return ok(**base, gateway_ref=row["gateway_ref"], message="Refund completed.")
    if row["status"] == "pending":
        return ok(**base, message=note or "Refund accepted and is being processed.")
    return fail(
        "PAYMENT_DECLINED",
        note or "The payment provider declined the refund. A human should follow up.",
        **base,
    )


def _finish(refund_id, status, gateway_ref, email, order_id, detail):
    with pool.connection() as conn:
        with conn.transaction():
            cur = conn.cursor()
            cur.execute(
                "UPDATE refunds SET status = %s, gateway_ref = %s, updated_at = now()"
                " WHERE refund_id = %s AND status = 'pending' RETURNING *",
                (status, gateway_ref, refund_id),
            )
            row = cur.fetchone()
            if row is None:  # someone else already settled it
                cur.execute("SELECT * FROM refunds WHERE refund_id = %s", (refund_id,))
                return cur.fetchone()
            audit(
                cur,
                "refund_settle",
                email,
                order_id,
                {"refund_id": refund_id},
                "ok" if status == "completed" else "error",
                detail,
            )
            return row


def settle(refund_id, email=None, order_id=None):
    """Phase 2. Safe to call again and again for the same refund."""
    try:
        with pool.connection() as conn:
            row = conn.execute(
                "SELECT * FROM refunds WHERE refund_id = %s", (refund_id,)
            ).fetchone()
        if row["status"] != "pending":
            return summarize(row)
        try:
            ref = mock_gateway.refund(row["idempotency_key"], row["amount"], row["order_id"])
        except mock_gateway.GatewayRejected as err:
            row = _finish(refund_id, "failed", None, email, order_id, "provider declined")
            return summarize(row, str(err))
        except mock_gateway.GatewayTimeout:
            with pool.connection() as conn:
                with conn.transaction():
                    audit(
                        conn.cursor(),
                        "refund_settle",
                        email,
                        order_id,
                        {"refund_id": refund_id},
                        "error",
                        "provider timeout",
                    )
            return summarize(
                row,
                "The payment provider did not respond. The refund is pending; "
                "check its status again shortly.",
            )
        row = _finish(refund_id, "completed", ref, email, order_id, "provider confirmed")
        return summarize(row)
    except Exception:
        log.exception("settle failed for refund %s", refund_id)
        return fail(
            "INTERNAL_ERROR",
            "Could not confirm the refund. It is recorded; check its status shortly.",
        )
