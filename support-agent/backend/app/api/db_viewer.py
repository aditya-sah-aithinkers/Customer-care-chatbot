"""Read-only database inspector endpoints (whitelisted views only; never client SQL)."""

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException

from app.config import DEMO_CUSTOMERS
from app.dependencies import db_connect
from app.operator_auth import require_operator

# Operator only (u5, FR8.1): 404 with operator mode off, 401 without the token.
router = APIRouter(prefix="/api", tags=["database"], dependencies=[Depends(require_operator)])

WRITE_TOOLS = [
    "issue_refund",
    "cancel_order",
    "issue_store_credit",
    "report_lost_package",
    "create_escalation",
    "add_ticket_note",
    "send_customer_email",
    "get_refund_status",
]

_CUSTOMER_OF_ORDER = (
    "(SELECT c.email FROM orders o JOIN customers c USING (customer_id) "
    "WHERE o.order_id = {alias}.order_id)"
)

DB_TABLES = {
    "orders": {
        "label": "Orders",
        "customer": True,
        "order": "changed_at DESC NULLS LAST, order_id",
        "about": "Every order with what was refunded or credited and what is still refundable.",
        "sql": """
            SELECT o.order_id, c.email AS customer, c.name, o.status, o.total,
                   COALESCE(r.refunded, 0) AS refunded, COALESCE(sc.credited, 0) AS store_credit,
                   o.total - COALESCE(r.refunded, 0) - COALESCE(sc.credited, 0)
                     AS remaining_refundable,
                   (SELECT string_agg(p.name || ' x' || i.qty, ', ' ORDER BY p.name)
                      FROM order_items i JOIN products p USING (product_id)
                     WHERE i.order_id = o.order_id) AS items,
                   o.placed_at, o.delivered_at,
                   (SELECT max(a.created_at) FROM audit_log a
                     WHERE a.order_id = o.order_id AND a.outcome = 'ok'
                       AND a.tool = ANY(%(write_tools)s)) AS changed_at
              FROM orders o JOIN customers c USING (customer_id)
              LEFT JOIN (SELECT order_id, sum(amount) AS refunded FROM refunds
                          WHERE status IN ('pending', 'completed') GROUP BY order_id) r
                   USING (order_id)
              LEFT JOIN (SELECT order_id, sum(amount) AS credited FROM store_credits
                          GROUP BY order_id) sc USING (order_id)""",
    },
    "refunds": {
        "label": "Refunds",
        "customer": True,
        "order": "refund_id DESC",
        "about": "Refunds to the original payment method: pending, completed or failed.",
        "sql": f"""
            SELECT r.refund_id, r.order_id, {_CUSTOMER_OF_ORDER.format(alias="r")} AS customer,
                   r.amount, r.status, r.reason, r.gateway_ref, r.idempotency_key,
                   r.created_at, r.updated_at, greatest(r.created_at, r.updated_at) AS changed_at
              FROM refunds r""",
    },
    "store_credits": {
        "label": "Store credit",
        "customer": True,
        "order": "credit_id DESC",
        "about": "Store credit given instead of a refund.",
        "sql": """
            SELECT s.credit_id, s.order_id, c.email AS customer, s.amount, s.reason,
                   s.idempotency_key, s.created_at, s.created_at AS changed_at
              FROM store_credits s JOIN customers c USING (customer_id)""",
    },
    "escalations": {
        "label": "Tickets",
        "customer": True,
        "order": "ticket DESC",
        "about": "Cases handed to the support team (create_escalation).",
        "sql": """
            SELECT e.escalation_id AS ticket, e.order_id, e.customer_email AS customer,
                   e.priority, e.status, e.summary,
                   (SELECT count(*) FROM ticket_notes n
                     WHERE n.escalation_id = e.escalation_id) AS notes,
                   e.created_at,
                   greatest(e.created_at, (SELECT max(n.created_at) FROM ticket_notes n
                                            WHERE n.escalation_id = e.escalation_id)) AS changed_at
              FROM escalations e""",
    },
    "ticket_notes": {
        "label": "Ticket notes",
        "customer": True,
        "order": "note_id DESC",
        "about": "Notes added to tickets.",
        "sql": """
            SELECT n.note_id, n.escalation_id AS ticket, e.customer_email AS customer, n.author,
                   n.note, n.created_at, n.created_at AS changed_at
              FROM ticket_notes n JOIN escalations e USING (escalation_id)""",
    },
    "outbox_emails": {
        "label": "Emails",
        "customer": True,
        "order": "email_id DESC",
        "about": "Emails the assistant queued for customers (nothing is really sent).",
        "sql": """
            SELECT email_id, to_email AS customer, subject, body, order_id, status, created_at,
                   created_at AS changed_at
              FROM outbox_emails""",
    },
    "lost_reports": {
        "label": "Lost parcels",
        "customer": True,
        "order": "report_id DESC",
        "about": "Lost-package reports.",
        "sql": f"""
            SELECT l.report_id, l.order_id, {_CUSTOMER_OF_ORDER.format(alias="l")} AS customer,
                   l.status, l.reason, l.details, l.created_at, l.created_at AS changed_at
              FROM lost_reports l""",
    },
    "audit_log": {
        "label": "Activity log",
        "customer": True,
        "order": "audit_id DESC",
        "about": "Every tool call the assistant (or the tool console) made, with its outcome.",
        "sql": """
            SELECT audit_id, created_at, tool, customer_email AS customer, order_id, outcome,
                   detail, args, created_at AS changed_at
              FROM audit_log""",
    },
    "gateway_ledger": {
        "label": "Payment gateway",
        "customer": True,
        "order": "created_at DESC",
        "about": "What the (mock) payment provider actually paid out.",
        "sql": f"""
            SELECT g.idempotency_key, g.order_id,
                   {_CUSTOMER_OF_ORDER.format(alias="g")} AS customer,
                   g.amount, g.gateway_ref, g.created_at, g.created_at AS changed_at
              FROM gateway_ledger g""",
    },
    "customers": {
        "label": "Customers",
        "customer": True,
        "order": "customer_id",
        "about": "Customer accounts.",
        "sql": """
            SELECT c.customer_id, c.email AS customer, c.name,
                   (SELECT count(*) FROM orders o WHERE o.customer_id = c.customer_id) AS orders,
                   c.created_at, NULL::timestamptz AS changed_at
              FROM customers c""",
    },
    "payments": {
        "label": "Payments",
        "customer": True,
        "order": "payment_id",
        "about": "What each customer paid for their order.",
        "sql": f"""
            SELECT p.payment_id, p.order_id, {_CUSTOMER_OF_ORDER.format(alias="p")} AS customer,
                   p.amount, p.method, p.paid_at, NULL::timestamptz AS changed_at
              FROM payments p""",
    },
    "shipments": {
        "label": "Shipments",
        "customer": True,
        "order": "shipment_id",
        "about": "Carrier, tracking number and latest tracking event.",
        "sql": f"""
            SELECT s.shipment_id, s.order_id, {_CUSTOMER_OF_ORDER.format(alias="s")} AS customer,
                   s.carrier, s.tracking_no, s.last_event, s.eta, NULL::timestamptz AS changed_at
              FROM shipments s""",
    },
    "products": {
        "label": "Products",
        "customer": False,
        "order": "product_id",
        "about": "The catalogue. returnable = false means final sale.",
        "sql": """
            SELECT product_id, name, price, returnable, NULL::timestamptz AS changed_at
              FROM products""",
    },
}


def _reset_time(conn):
    if conn.execute("SELECT to_regclass('demo_meta') AS t").fetchone()["t"]:
        row = conn.execute("SELECT reset_at FROM demo_meta WHERE id = 1").fetchone()
        if row:
            return row["reset_at"]
    return None


def _plain(value):
    if isinstance(value, Decimal):
        return str(value.quantize(Decimal("0.01")))
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


@router.get("/db")
async def db_summary():
    with db_connect() as conn:
        since = _reset_time(conn)
        tables = []
        for name, spec in DB_TABLES.items():
            row = conn.execute(
                "SELECT count(*) AS total, "
                "count(*) FILTER (WHERE changed_at > %(since)s) AS changed "
                f"FROM ({spec['sql']}) t",
                {"since": since, "write_tools": WRITE_TOOLS},
            ).fetchone()
            tables.append(
                {
                    "name": name,
                    "label": spec["label"],
                    "about": spec["about"],
                    "total": row["total"],
                    "changed": row["changed"],
                }
            )
        gateway = conn.execute("SELECT mode FROM gateway_settings WHERE id = 1").fetchone()
    return {
        "reset_at": _plain(since),
        "gateway_mode": gateway["mode"] if gateway else None,
        "demo_customers": DEMO_CUSTOMERS,
        "tables": tables,
    }


@router.get("/db/{name}")
async def db_table(
    name: str, q: str = "", scope: str = "demo", changed: bool = False, limit: int = 300
):
    spec = DB_TABLES.get(name)
    if spec is None:
        raise HTTPException(404, "Unknown table")
    limit = max(1, min(limit, 1000))
    filters = []
    if q.strip():
        filters.append("row_to_json(t)::text ILIKE %(pattern)s")
    if scope == "demo" and spec["customer"]:
        filters.append("t.customer = ANY(%(demo)s)")
    if changed:
        filters.append("t.changed_at > %(since)s")
    where = f"WHERE {' AND '.join(filters)}" if filters else ""
    with db_connect() as conn:
        since = _reset_time(conn)
        params = {
            "since": since,
            "write_tools": WRITE_TOOLS,
            "demo": DEMO_CUSTOMERS,
            "pattern": f"%{q.strip()}%",
        }
        total = conn.execute(
            f"SELECT count(*) AS n FROM ({spec['sql']}) t {where}", params
        ).fetchone()["n"]
        cur = conn.execute(
            f"SELECT * FROM ({spec['sql']}) t {where} ORDER BY {spec['order']} LIMIT {limit}",
            params,
        )
        columns = [col.name for col in cur.description if col.name != "changed_at"]
        rows = []
        for row in cur.fetchall():
            changed_at = row.get("changed_at")
            rows.append(
                {
                    "_changed": bool(since and changed_at and changed_at > since),
                    **{col: _plain(row[col]) for col in columns},
                }
            )
    return {
        "table": name,
        "label": spec["label"],
        "about": spec["about"],
        "columns": columns,
        "rows": rows,
        "total": total,
        "shown": len(rows),
        "scope": scope,
    }
