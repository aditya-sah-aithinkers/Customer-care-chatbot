"""Helpers shared by all four MCP servers.

Every tool follows the same pattern:

    def work(cur):            # the tool's real logic, runs inside a transaction
        ...
        return ok(...)        # or raise ToolError("CODE", "message")
    return run_tool("tool_name", email, order_id, args, work)

run_tool takes care of the transaction, the audit log row (for every outcome),
and turning errors into structured results the AI agent can act on.
"""

import json
import logging
import re
from decimal import Decimal, InvalidOperation

import psycopg

from mcp_server.database import pool

log = logging.getLogger("support-tools")  # logs go to stderr; stdout belongs to MCP

NOT_FOUND_MSG = "No such order for this customer."
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
KEY_RE = re.compile(r"^[A-Za-z0-9_.:-]{8,80}$")


class ToolError(Exception):
    """A refusal or bad input. Becomes {success: False, code, message}."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def ok(**fields):
    return {"success": True, **fields}


def fail(code, message, **fields):
    return {"success": False, "code": code, "message": message, **fields}


def money(value):
    return str(Decimal(value).quantize(Decimal("0.01")))


def iso(value):
    return value.isoformat() if value is not None else None


def parse_amount(value):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as err:
        raise ToolError("INVALID_INPUT", "Amount must be a number.") from err
    if not amount.is_finite() or amount <= 0 or amount > Decimal("100000"):
        raise ToolError("INVALID_INPUT", "Amount must be greater than 0.")
    if amount != amount.quantize(Decimal("0.01")):
        raise ToolError("INVALID_INPUT", "Amount can have at most 2 decimal places.")
    return amount.quantize(Decimal("0.01"))


def clean_text(value, field, max_len, required=True):
    text = (value or "").strip()
    if required and not text:
        raise ToolError("INVALID_INPUT", f"{field} must not be empty.")
    if len(text) > max_len:
        raise ToolError("INVALID_INPUT", f"{field} must be at most {max_len} characters.")
    return text


def clean_email(value):
    email = (value or "").strip().lower()
    if len(email) > 254 or not EMAIL_RE.match(email):
        raise ToolError("INVALID_INPUT", "A valid customer email is required.")
    return email


def clean_key(value):
    key = (value or "").strip()
    if not KEY_RE.match(key):
        raise ToolError(
            "INVALID_INPUT",
            "idempotency_key must be 8-80 characters: letters, digits, _ . : -",
        )
    return key


def audit(cur, tool, email, order_id, args, outcome, detail):
    cur.execute(
        "INSERT INTO audit_log(tool, customer_email, order_id, args, outcome, detail)"
        " VALUES (%s, %s, %s, %s::jsonb, %s, %s)",
        (tool, email, order_id, json.dumps(args, default=str), outcome, detail),
    )


def _audit_alone(tool, email, order_id, args, outcome, detail):
    """Write an audit row in its own transaction (used after a failure)."""
    try:
        with pool.connection() as conn:
            with conn.transaction():
                audit(conn.cursor(), tool, email, order_id, args, outcome, detail)
    except Exception:
        log.exception("could not write audit row")


def run_tool(tool, email, order_id, args, work):
    """Run work(cur) in a transaction. Always writes one audit row.

    ToolError -> rolled back, audited as 'denied', returned as a structured error.
    Anything else -> audited as 'error', and the agent gets a generic message
    (never a raw exception or SQL).
    """
    try:
        with pool.connection() as conn:
            with conn.transaction():
                cur = conn.cursor()
                try:
                    with conn.transaction():  # savepoint: undo work's writes on denial
                        result = work(cur)
                except ToolError as err:
                    audit(cur, tool, email, order_id, args, "denied", err.code)
                    return fail(err.code, err.message)
                outcome = "ok" if result.get("success") else "denied"
                detail = result.get("code") or result.get("status") or "done"
                audit(cur, tool, email, order_id, args, outcome, detail)
                return result
    except psycopg.errors.UniqueViolation:
        _audit_alone(tool, email, order_id, args, "denied", "CONFLICT")
        return fail(
            "CONFLICT",
            "A conflicting request was already processed. Check its status before retrying.",
        )
    except Exception:
        log.exception("tool %s failed", tool)
        _audit_alone(tool, email, order_id, args, "error", "internal error")
        return fail(
            "INTERNAL_ERROR",
            "Something went wrong on our side. Try again once, then escalate to a human.",
        )
