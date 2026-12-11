"""The web UI's database viewer (GET /api/db, GET /api/db/{table}).

Runs the endpoints against the test database without starting the MCP servers (no lifespan).
"""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture
def client(seeded_database, operator_on):
    from app import config as app_config
    from app import main as app_main

    assert app_config.DATABASE_URL.endswith("_test")
    # no `with`: the MCP servers are not started; the viewer is an operator route (u5)
    return TestClient(app_main.app, headers=operator_on)


def test_every_table_loads(client):
    summary = client.get("/api/db").json()
    names = [t["name"] for t in summary["tables"]]
    assert names[:2] == ["orders", "refunds"] and "audit_log" in names
    assert summary["reset_at"]  # written by migration 004
    for name in names:
        data = client.get(f"/api/db/{name}", params={"scope": "all", "limit": 5}).json()
        assert data["columns"] and "changed_at" not in data["columns"], name
        assert data["shown"] <= 5 and data["total"] >= data["shown"], name


def test_only_listed_tables_can_be_read(client):
    assert client.get("/api/db/pg_user").status_code == 404
    assert client.get("/api/db/orders;DROP TABLE orders").status_code == 404
    assert client.get("/api/db/orders", params={"q": "'; DROP TABLE orders; --"}).status_code == 200
    assert client.get("/api/db/orders", params={"scope": "all"}).json()["total"] > 0


def test_orders_show_money_and_filters_work(client):
    demo = client.get("/api/db/orders").json()
    assert {r["customer"] for r in demo["rows"]} <= set(
        client.get("/api/db").json()["demo_customers"]
    )
    e1001 = client.get("/api/db/orders", params={"q": "E1001"}).json()["rows"]
    assert len(e1001) == 1
    row = e1001[0]
    assert row["total"] == "59.99" and row["items"] == "Running shoes x1"
    total, refunded, credit = (float(row[k]) for k in ("total", "refunded", "store_credit"))
    assert float(row["remaining_refundable"]) == pytest.approx(total - refunded - credit)


def test_changes_after_the_reset_are_flagged(client, server, db, key, order_factory):
    order_id, email = order_factory(total="30.00")
    result = server.issue_refund(order_id, email, 30.00, "viewer test", key())  # payments server
    assert result["success"]
    db.execute(
        "INSERT INTO demo_meta (id, reset_at) VALUES (1, now() - interval '1 hour') "
        "ON CONFLICT (id) DO UPDATE SET reset_at = EXCLUDED.reset_at"
    )
    db.commit()
    orders = client.get(
        "/api/db/orders", params={"scope": "all", "changed": "true", "q": order_id}
    ).json()
    assert orders["total"] == 1 and orders["rows"][0]["_changed"]
    assert orders["rows"][0]["remaining_refundable"] == "0.00"
    refunds = client.get("/api/db/refunds", params={"scope": "all", "q": order_id}).json()["rows"]
    assert refunds and all(r["_changed"] for r in refunds)


def test_reset_scripts_run_under_a_selector_event_loop():
    """`uvicorn --reload` on Windows runs a SelectorEventLoop, which cannot start child processes
    with asyncio. The reset must still be able to run its scripts (and report real errors)."""
    import asyncio

    from app.api import admin as admin_api

    async def run():
        ok = await admin_api.run_command("-c", "print('seeded')")
        try:
            await admin_api.run_command("-c", "import sys; sys.exit('boom')")
        except RuntimeError as err:
            return ok, str(err)
        return ok, ""

    loop = asyncio.SelectorEventLoop()
    try:
        ok, failure = loop.run_until_complete(run())
    finally:
        loop.close()
    assert ok.strip() == "seeded"
    assert "exited with code 1" in failure and "boom" in failure
