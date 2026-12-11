"""Tests for the four MCP servers, using the seeded edge-case orders E1001-E1014.

Tools are plain Python functions, so we call them directly (no MCP client needed).
"""

import threading
from decimal import Decimal

import pytest

from mcp_server import mock_gateway
from mcp_server import orders_server as orders
from mcp_server import payments_server as payments
from mcp_server import shipping_server as shipping
from mcp_server import tickets_server as tickets


def audit_rows(db, tool, order_id, outcome):
    return db.execute(
        "SELECT detail FROM audit_log WHERE tool = %s AND order_id = %s AND outcome = %s"
        " ORDER BY audit_id DESC",
        (tool, order_id, outcome),
    ).fetchall()


# ---------------------------------------------------------------- Orders ---


def test_wrong_customer_looks_like_missing_order():
    wrong = orders.verify_customer("mina@example.com", "E1001")  # ravi's order
    missing = orders.verify_customer("mina@example.com", "ZZ-NOPE")
    assert wrong == missing
    assert wrong["success"] is False and wrong["code"] == "ORDER_NOT_FOUND"


def test_verify_and_status_for_owner():
    assert (
        orders.verify_customer("RAVI@example.com", "E1001")["verified"] is True
    )  # case-insensitive
    st = orders.get_order_status("E1007", "omar@example.com")
    assert st["success"] and st["refunded"] == "60.00" and st["remaining_refundable"] == "24.48"
    assert any(i["name"] == "Jeans" for i in st["items"])
    assert orders.get_order_status("E1006", "lena@example.com")["items"][0]["final_sale"] is True


def test_list_orders_needs_proof():
    ok = orders.list_customer_orders("ravi@example.com", "E1001")
    assert ok["success"] and {"E1001", "E1005"} <= {o["order_id"] for o in ok["orders"]}
    assert orders.list_customer_orders("mina@example.com", "E1001")["code"] == "ORDER_NOT_FOUND"


def test_cancel_order():
    res = orders.cancel_order("E1005", "ravi@example.com", "ordered by mistake")
    assert res["success"] and res["cancelled"] and res["status"] == "completed"
    assert res["refunded"] == "15.00"
    again = orders.cancel_order("E1005", "ravi@example.com", "ordered by mistake")
    assert again["success"] and again["duplicate"] is True
    assert orders.cancel_order("E1001", "ravi@example.com", "x")["code"] == "NOT_CANCELLABLE"
    assert orders.cancel_order("E1005", "mina@example.com", "x")["code"] == "ORDER_NOT_FOUND"


# -------------------------------------------------------------- Payments ---


def test_refund_happy_path_idempotency_and_audit(db, key):
    k = key()
    first = payments.issue_refund("E1001", "ravi@example.com", 59.99, "too small", k)
    assert first["success"] and first["status"] == "completed" and first["refunded"] == "59.99"

    again = payments.issue_refund("E1001", "ravi@example.com", 59.99, "too small", k)
    assert again["success"] and again["duplicate"] is True
    assert again["refund_id"] == first["refund_id"]
    n = db.execute("SELECT count(*) AS n FROM refunds WHERE order_id = 'E1001'").fetchone()["n"]
    assert n == 1

    clash = payments.issue_refund("E1001", "ravi@example.com", 10.00, "different", k)
    assert clash["code"] == "IDEMPOTENCY_KEY_MISMATCH"
    assert audit_rows(db, "issue_refund", "E1001", "ok")
    assert (
        audit_rows(db, "issue_refund", "E1001", "denied")[0]["detail"] == "IDEMPOTENCY_KEY_MISMATCH"
    )


@pytest.mark.parametrize(
    "order_id,email,amount,code",
    [
        ("E1002", "mina@example.com", 149.00, "NEEDS_HUMAN"),
        ("E1003", "john@example.com", 19.99, "NOT_DELIVERED"),
        ("E1004", "sara@example.com", 45.00, "WINDOW_EXPIRED"),
        ("E1006", "lena@example.com", 50.00, "NOT_RETURNABLE"),
        ("E1007", "omar@example.com", 25.00, "EXCEEDS_BALANCE"),
        ("E1008", "mina@example.com", 10.00, "EXCEEDS_BALANCE"),
        ("E1011", "omar@example.com", 10.00, "NOT_DELIVERED"),
        ("E1001", "mina@example.com", 10.00, "ORDER_NOT_FOUND"),  # someone else's order
    ],
)
def test_refund_denials_are_audited(db, key, order_id, email, amount, code):
    res = payments.issue_refund(order_id, email, amount, "test", key())
    assert res["success"] is False and res["code"] == code
    assert audit_rows(db, "issue_refund", order_id, "denied")[0]["detail"] == code


def test_window_and_limit_boundaries():
    assert payments.check_refund_eligibility("E1009", "john@example.com", 49.00)["eligible"]
    assert payments.check_refund_eligibility("E1010", "sara@example.com", 100.00)["eligible"]
    assert (
        payments.check_refund_eligibility("E1010", "sara@example.com", 100.01)["code"]
        == "EXCEEDS_BALANCE"
    )
    full = payments.check_refund_eligibility("E1012", "lena@example.com", 269.50)
    assert full["code"] == "NEEDS_HUMAN"
    assert payments.check_refund_eligibility("E1012", "lena@example.com", 60.00)["eligible"]


def test_cumulative_refunds_over_100_need_human_review(key):
    first = payments.issue_refund("E1012", "lena@example.com", 89.83, "first partial refund", key())
    assert first["success"] and first["status"] == "completed"

    next_refund = payments.check_refund_eligibility("E1012", "lena@example.com", 89.83)
    assert next_refund["code"] == "NEEDS_HUMAN"

    exact_limit = payments.issue_refund("E1012", "lena@example.com", 10.17, "reach limit", key())
    assert exact_limit["success"] and exact_limit["status"] == "completed"
    over_limit = payments.issue_refund("E1012", "lena@example.com", 0.01, "exceed limit", key())
    assert over_limit["code"] == "NEEDS_HUMAN"


@pytest.mark.parametrize("amount", [0, -5, 1.234, 10_000_000])
def test_bad_amounts_rejected(key, amount):
    res = payments.issue_refund("E1001", "ravi@example.com", amount, "x", key())
    assert res["code"] == "INVALID_INPUT"


def test_bad_idempotency_key_rejected():
    assert (
        payments.issue_refund("E1001", "ravi@example.com", 5, "x", "short")["code"]
        == "INVALID_INPUT"
    )


def test_two_simultaneous_refunds_only_one_wins(db, key):
    """E1007 has 24.48 left. Two 20.00 refunds at the same moment: exactly one may succeed."""
    barrier = threading.Barrier(2)
    results = []

    def attempt():
        barrier.wait()
        results.append(payments.issue_refund("E1007", "omar@example.com", 20.00, "race", key()))

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    wins = [r for r in results if r["success"]]
    losses = [r for r in results if not r["success"]]
    assert len(wins) == 1 and losses[0]["code"] == "EXCEEDS_BALANCE"
    total = db.execute(
        "SELECT COALESCE(SUM(amount), 0) AS s FROM refunds WHERE order_id = 'E1007'"
    ).fetchone()["s"]
    assert total <= Decimal("84.48")


def test_same_key_at_the_same_time_pays_once(db, fresh_order, key):
    order_id, email, _ = fresh_order()
    k = key()
    barrier = threading.Barrier(2)
    results = []

    def attempt():
        barrier.wait()
        results.append(payments.issue_refund(order_id, email, 10.00, "double click", k))

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert all(r["success"] for r in results)
    assert (
        db.execute("SELECT count(*) AS n FROM refunds WHERE order_id = %s", (order_id,)).fetchone()[
            "n"
        ]
        == 1
    )
    assert (
        db.execute(
            "SELECT count(*) AS n FROM gateway_ledger WHERE idempotency_key = %s", (k,)
        ).fetchone()["n"]
        == 1
    )


def test_gateway_decline_releases_the_money(fresh_order, key):
    order_id, email, total = fresh_order()
    mock_gateway.set_mode("reject")
    res = payments.issue_refund(order_id, email, float(total), "declined", key())
    assert (
        res["success"] is False and res["code"] == "PAYMENT_DECLINED" and res["status"] == "failed"
    )
    mock_gateway.set_mode("ok")
    retry = payments.issue_refund(order_id, email, float(total), "retry", key())
    assert retry["success"] and retry["status"] == "completed"


def test_timeout_after_provider_paid_is_reconciled_without_double_payment(db, fresh_order, key):
    order_id, email, total = fresh_order()
    k = key()
    mock_gateway.set_mode("timeout_after")  # provider pays, reply is lost
    res = payments.issue_refund(order_id, email, float(total), "timeout", k)
    assert res["success"] and res["status"] == "pending"
    # the money is reserved while pending: no second refund possible
    assert (
        payments.issue_refund(order_id, email, float(total), "again", key())["code"]
        == "EXCEEDS_BALANCE"
    )
    mock_gateway.set_mode("ok")
    done = payments.get_refund_status(res["refund_id"], email)
    assert done["success"] and done["status"] == "completed"
    assert (
        db.execute(
            "SELECT count(*) AS n FROM gateway_ledger WHERE idempotency_key = %s", (k,)
        ).fetchone()["n"]
        == 1
    )


def test_timeout_before_provider_is_retried(db, fresh_order, key):
    order_id, email, total = fresh_order()
    k = key()
    mock_gateway.set_mode("timeout_before")  # request never arrived
    res = payments.issue_refund(order_id, email, float(total), "timeout", k)
    assert res["status"] == "pending"
    assert (
        db.execute(
            "SELECT count(*) AS n FROM gateway_ledger WHERE idempotency_key = %s", (k,)
        ).fetchone()["n"]
        == 0
    )
    still = payments.get_refund_status(res["refund_id"], email)  # still down
    assert still["status"] == "pending"
    mock_gateway.set_mode("ok")
    assert payments.get_refund_status(res["refund_id"], email)["status"] == "completed"
    stranger = "mina@example.com" if email != "mina@example.com" else "ravi@example.com"
    assert payments.get_refund_status(res["refund_id"], stranger)["code"] == "REFUND_NOT_FOUND"


def test_store_credit_counts_against_balance(fresh_order, key):
    order_id, email, total = fresh_order()
    k = key()
    res = payments.issue_store_credit(order_id, email, 10.00, "goodwill", k)
    assert res["success"] and res["credit"] == "10.00"
    assert payments.issue_store_credit(order_id, email, 10.00, "goodwill", k)["duplicate"] is True
    assert (
        payments.issue_store_credit(order_id, email, 11.00, "goodwill", k)["code"]
        == "IDEMPOTENCY_KEY_MISMATCH"
    )
    st = orders.get_order_status(order_id, email)
    assert st["store_credit"] == "10.00"
    assert Decimal(st["remaining_refundable"]) == total - Decimal("10.00")


# -------------------------------------------------------------- Shipping ---


def test_tracking_and_estimates():
    t = shipping.track_shipment("E1013", "mina@example.com")
    assert t["success"] and t["delayed"] is True
    assert shipping.track_shipment("E1005", "ravi@example.com")["code"] in (
        "NOT_SHIPPED",
        "ORDER_NOT_FOUND",
    )
    late = shipping.get_delivery_estimate("E1013", "mina@example.com")
    assert late["delayed"] is True and late["days_late"] >= 5
    assert shipping.get_delivery_estimate("E1001", "ravi@example.com")["delivered"] is True
    assert shipping.track_shipment("E1013", "john@example.com")["code"] == "ORDER_NOT_FOUND"


def test_lost_package_unlocks_refund_without_delivery():
    before = payments.check_refund_eligibility("E1013", "mina@example.com", 79.00)
    assert before["code"] == "NOT_DELIVERED"
    report = shipping.report_lost_package("E1013", "mina@example.com", "never arrived")
    assert report["success"]
    assert shipping.report_lost_package("E1013", "mina@example.com", "again")["duplicate"] is True
    after = payments.check_refund_eligibility("E1013", "mina@example.com", 79.00)
    assert after["eligible"] is True


def test_not_overdue_shipment_cannot_be_reported_lost():
    res = shipping.report_lost_package("E1003", "john@example.com", "impatient")
    assert res["success"] is False and res["code"] == "PACKAGE_NOT_OVERDUE"


def test_carrier_exception_counts_as_lost():
    assert shipping.report_lost_package("E1014", "john@example.com", "lost")["success"]


# --------------------------------------------------------------- Tickets ---


def test_escalation_lifecycle_and_ownership():
    t = tickets.create_escalation(
        "ravi@example.com", "Wants a refund above the limit", "high", "E1001"
    )
    assert t["success"] and t["status"] == "open"
    tid = t["escalation_id"]
    assert tickets.add_ticket_note(tid, "ravi@example.com", "Any update?")["success"]
    st = tickets.get_ticket_status(tid, "ravi@example.com")
    assert st["priority"] == "high" and st["last_note"]["note"] == "Any update?"
    assert tickets.get_ticket_status(tid, "mina@example.com")["code"] == "TICKET_NOT_FOUND"
    assert tickets.add_ticket_note(tid, "mina@example.com", "hi")["code"] == "TICKET_NOT_FOUND"


def test_escalation_validation():
    assert tickets.create_escalation("ravi@example.com", "x", "panic")["code"] == "INVALID_INPUT"
    assert tickets.create_escalation("ravi@example.com", "   ")["code"] == "INVALID_INPUT"
    assert tickets.create_escalation("ravi@example.com", "x" * 1001)["code"] == "INVALID_INPUT"
    assert (
        tickets.create_escalation("mina@example.com", "x", "low", "E1001")["code"]
        == "ORDER_NOT_FOUND"
    )


def test_too_many_open_escalations():
    codes = [
        tickets.create_escalation("lena@example.com", f"case {i}")["success"] for i in range(3)
    ]
    assert all(codes)
    assert tickets.create_escalation("lena@example.com", "one more")["code"] == "TOO_MANY_OPEN"


def test_email_guardrails():
    assert (
        tickets.send_customer_email("stranger@nowhere.test", "Hi", "Hello")["code"]
        == "RECIPIENT_NOT_ALLOWED"
    )
    assert (
        tickets.send_customer_email("omar@example.com", "Hi", "x", "E1001")["code"]
        == "ORDER_NOT_FOUND"
    )
    sent = [
        tickets.send_customer_email("omar@example.com", f"Update {i}", "Your refund is on the way.")
        for i in range(5)
    ]
    assert all(s["success"] and s["status"] == "queued" for s in sent)
    assert tickets.send_customer_email("omar@example.com", "Spam", "x")["code"] == "RATE_LIMITED"
