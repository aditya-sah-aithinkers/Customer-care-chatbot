"""Tickets MCP server (4 tools): create_escalation, get_ticket_status,
add_ticket_note, send_customer_email."""

from mcp.server.fastmcp import FastMCP

from mcp_server import policy
from mcp_server.common import ToolError, clean_email, clean_text, iso, ok, run_tool

mcp = FastMCP("tickets")

PRIORITIES = ("low", "normal", "high", "urgent")
MAX_OPEN_ESCALATIONS = 3
MAX_EMAILS_PER_HOUR = 5


def _own_ticket(cur, escalation_id, email):
    cur.execute(
        "SELECT * FROM escalations WHERE escalation_id = %s AND lower(customer_email) = lower(%s)",
        (escalation_id, email),
    )
    row = cur.fetchone()
    if not row:
        raise ToolError("TICKET_NOT_FOUND", "No such ticket for this customer.")
    return row


@mcp.tool()
def create_escalation(
    customer_email: str, summary: str, priority: str = "normal", order_id: str | None = None
) -> dict:
    """Hand the case to a human. Write a short summary of what the customer wants and what
    was already tried. priority: low, normal, high or urgent. order_id is optional but,
    if given, must belong to the customer."""

    def work(cur):
        email = clean_email(customer_email)
        text = clean_text(summary, "summary", 1000)
        prio = (priority or "").strip().lower()
        if prio not in PRIORITIES:
            raise ToolError("INVALID_INPUT", f"priority must be one of {', '.join(PRIORITIES)}.")
        if order_id:
            policy.require_order(cur, order_id, email)
        cur.execute(
            "SELECT count(*) AS n FROM escalations WHERE lower(customer_email) = %s"
            " AND status = 'open'",
            (email,),
        )
        if cur.fetchone()["n"] >= MAX_OPEN_ESCALATIONS:
            raise ToolError(
                "TOO_MANY_OPEN",
                "This customer already has several open tickets. "
                "Add a note to an existing ticket instead.",
            )
        cur.execute(
            "INSERT INTO escalations (order_id, customer_email, summary, priority)"
            " VALUES (%s, %s, %s, %s) RETURNING escalation_id",
            (order_id or None, email, text, prio),
        )
        return ok(escalation_id=cur.fetchone()["escalation_id"], status="open", priority=prio)

    return run_tool(
        "create_escalation",
        customer_email,
        order_id,
        {"summary": summary, "priority": priority, "order_id": order_id},
        work,
    )


@mcp.tool()
def get_ticket_status(escalation_id: int, customer_email: str) -> dict:
    """Status, priority and latest note of a ticket. Only works for the ticket's owner."""

    def work(cur):
        email = clean_email(customer_email)
        t = _own_ticket(cur, escalation_id, email)
        cur.execute(
            "SELECT author, note, created_at FROM ticket_notes WHERE escalation_id = %s"
            " ORDER BY note_id DESC LIMIT 1",
            (escalation_id,),
        )
        last = cur.fetchone()
        return ok(
            escalation_id=t["escalation_id"],
            status=t["status"],
            priority=t["priority"],
            order_id=t["order_id"],
            created_at=iso(t["created_at"]),
            last_note=None
            if not last
            else {
                "author": last["author"],
                "note": last["note"],
                "created_at": iso(last["created_at"]),
            },
        )

    return run_tool(
        "get_ticket_status", customer_email, None, {"escalation_id": escalation_id}, work
    )


@mcp.tool()
def add_ticket_note(escalation_id: int, customer_email: str, note: str) -> dict:
    """Add a note from the customer to one of their open tickets."""

    def work(cur):
        email = clean_email(customer_email)
        text = clean_text(note, "note", 1000)
        t = _own_ticket(cur, escalation_id, email)
        if t["status"] != "open":
            raise ToolError("TICKET_CLOSED", "This ticket is closed. Create a new one.")
        cur.execute(
            "INSERT INTO ticket_notes (escalation_id, author, note)"
            " VALUES (%s, 'customer', %s) RETURNING note_id",
            (escalation_id, text),
        )
        return ok(note_id=cur.fetchone()["note_id"], escalation_id=escalation_id)

    return run_tool("add_ticket_note", customer_email, None, {"escalation_id": escalation_id}, work)


@mcp.tool()
def send_customer_email(
    customer_email: str, subject: str, body: str, order_id: str | None = None
) -> dict:
    """Queue an email to a customer. Only known customers, max 5 emails per hour each.
    If order_id is given it must belong to the customer. Emails go to an outbox table."""

    def work(cur):
        email = clean_email(customer_email)
        subj = clean_text(subject, "subject", 150)
        text = clean_text(body, "body", 2000)
        cur.execute("SELECT 1 FROM customers WHERE lower(email) = %s", (email,))
        if not cur.fetchone():
            raise ToolError("RECIPIENT_NOT_ALLOWED", "Emails can only go to known customers.")
        if order_id:
            policy.require_order(cur, order_id, email)
        cur.execute(
            "SELECT count(*) AS n FROM outbox_emails WHERE lower(to_email) = %s"
            " AND created_at > now() - interval '1 hour'",
            (email,),
        )
        if cur.fetchone()["n"] >= MAX_EMAILS_PER_HOUR:
            raise ToolError("RATE_LIMITED", "Too many emails sent to this customer recently.")
        cur.execute(
            "INSERT INTO outbox_emails (to_email, subject, body, order_id)"
            " VALUES (%s, %s, %s, %s) RETURNING email_id",
            (email, subj, text, order_id or None),
        )
        return ok(email_id=cur.fetchone()["email_id"], status="queued")

    return run_tool(
        "send_customer_email",
        customer_email,
        order_id,
        {"subject": subject, "order_id": order_id},
        work,
    )


if __name__ == "__main__":
    mcp.run()
