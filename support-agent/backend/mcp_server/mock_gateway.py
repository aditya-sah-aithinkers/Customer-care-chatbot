"""A fake payment provider with its own state, so we can practise failure handling.

Modes (row id=1 in gateway_settings, flipped by the UI):
  ok              refund goes through
  reject          the provider declines it
  timeout_after   the provider DID process it, but the reply is lost  (the nasty case)
  timeout_before  the request never reached the provider

Calls are idempotent by key: asking twice with the same key never pays twice.
"""

import uuid

from mcp_server.database import pool

MODES = ("ok", "reject", "timeout_after", "timeout_before")


class GatewayTimeout(Exception):
    pass


class GatewayRejected(Exception):
    pass


def get_mode():
    with pool.connection() as conn:
        row = conn.execute("SELECT mode FROM gateway_settings WHERE id = 1").fetchone()
    return row["mode"] if row else "ok"


def set_mode(mode):
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    with pool.connection() as conn:
        conn.execute(
            "INSERT INTO gateway_settings (id, mode) VALUES (1, %s)"
            " ON CONFLICT (id) DO UPDATE SET mode = EXCLUDED.mode",
            (mode,),
        )


def _ledger_ref(key):
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT gateway_ref FROM gateway_ledger WHERE idempotency_key = %s", (key,)
        ).fetchone()
    return row["gateway_ref"] if row else None


def refund(key, amount, order_id):
    """Send a refund to the 'provider'. Returns the provider's reference."""
    mode = get_mode()
    existing = _ledger_ref(key)
    if existing:
        return existing  # already processed: same answer, no second payout
    if mode == "timeout_before":
        raise GatewayTimeout("no response")
    if mode == "reject":
        raise GatewayRejected("The card issuer declined the refund.")
    with pool.connection() as conn:
        conn.execute(
            "INSERT INTO gateway_ledger (idempotency_key, order_id, amount, gateway_ref)"
            " VALUES (%s, %s, %s, %s) ON CONFLICT (idempotency_key) DO NOTHING",
            (key, order_id, amount, "gw_" + uuid.uuid4().hex[:12]),
        )
    ref = _ledger_ref(key)
    if mode == "timeout_after":
        raise GatewayTimeout("response lost")
    return ref
