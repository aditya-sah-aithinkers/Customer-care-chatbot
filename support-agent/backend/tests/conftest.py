import importlib
import importlib.util
import os
import sys
import uuid
from decimal import Decimal
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict
from session_helpers import session_ids  # noqa: F401  (fixture shared by the u4 session tests)

ROOT = Path(__file__).resolve().parents[1]
MCP_SERVER_DIR = ROOT / "mcp_server"
DATABASE_URL_TEST = os.getenv(
    "DATABASE_URL_TEST",
    "postgresql://support:support@localhost:5432/shop_test",
)

# Ensure any import of mcp_server.db uses the test database, never DATABASE_URL.
os.environ["DATABASE_URL"] = DATABASE_URL_TEST
os.environ["EMBEDDING_PROVIDER"] = "hash"
if str(MCP_SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(MCP_SERVER_DIR))
RAG_DIR = ROOT / "rag"
if str(RAG_DIR) not in sys.path:
    sys.path.insert(0, str(RAG_DIR))


def _validated_database_config():
    config = conninfo_to_dict(DATABASE_URL_TEST)
    database_name = config.get("dbname")
    if not database_name or not database_name.endswith("_test"):
        raise RuntimeError(
            "Refusing to run tests: DATABASE_URL_TEST must name a database "
            "whose name ends with '_test'."
        )
    return config, database_name


DATABASE_CONFIG, DATABASE_NAME = _validated_database_config()


def _create_database_if_missing(config, database_name):
    admin_config = dict(config)
    admin_config["dbname"] = "postgres"
    with psycopg.connect(**admin_config, autocommit=True) as conn:
        exists = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (database_name,)
        ).fetchone()
        if not exists:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database_name)))


@pytest.fixture(scope="session")
def seeded_database():
    _create_database_if_missing(DATABASE_CONFIG, DATABASE_NAME)
    seed_path = ROOT / "db" / "seed.py"
    spec = importlib.util.spec_from_file_location("support_agent_seed", seed_path)
    seed_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed_module)
    seed_module.seed(DATABASE_URL_TEST, apply_schema=True)

    with psycopg.connect(DATABASE_URL_TEST) as conn:
        for path in sorted((ROOT / "db" / "migrations").glob("*.sql")):
            conn.execute(path.read_text(encoding="utf-8"))
        conn.commit()

    ingest = importlib.import_module("ingest")
    ingest.run()
    return DATABASE_URL_TEST


@pytest.fixture(scope="session")
def server(seeded_database):
    return importlib.import_module("payments_server")


@pytest.fixture(scope="session")
def test_pool(server):
    return importlib.import_module("database").pool


@pytest.fixture
def db(test_pool):
    with test_pool.connection() as conn:
        yield conn


@pytest.fixture
def restore_kb(seeded_database):
    """For tests that change kb_chunks: re-sync the real knowledge/ folder afterwards (u3)."""
    ingest = importlib.import_module("ingest")
    yield
    report = ingest.run(ROOT / "knowledge", sync=True)
    assert not report["refused"] and not report["skipped"], report


@pytest.fixture
def write_scope(test_pool):
    prefix = f"test-{uuid.uuid4().hex}-"
    order_ids = []

    def key(suffix):
        return prefix + suffix

    def register_order(order_id):
        order_ids.append(order_id)
        return order_id

    yield key, register_order

    with test_pool.connection() as conn:
        with conn.transaction():
            cur = conn.cursor()
            cur.execute("DELETE FROM gateway_ledger WHERE idempotency_key LIKE %s", (prefix + "%",))
            cur.execute("DELETE FROM store_credits WHERE idempotency_key LIKE %s", (prefix + "%",))
            cur.execute("DELETE FROM refunds WHERE idempotency_key LIKE %s", (prefix + "%",))
            cur.execute("DELETE FROM refunds WHERE idempotency_key = %s", ("cancel-E1005",))
            cur.execute("UPDATE orders SET status='processing' WHERE order_id='E1005'")
            cur.execute("DELETE FROM escalations WHERE summary LIKE %s", (prefix + "%",))
            for order_id in order_ids:
                cur.execute("DELETE FROM refunds WHERE order_id=%s", (order_id,))
                cur.execute("DELETE FROM shipments WHERE order_id=%s", (order_id,))
                cur.execute("DELETE FROM payments WHERE order_id=%s", (order_id,))
                cur.execute("DELETE FROM order_items WHERE order_id=%s", (order_id,))
                cur.execute("DELETE FROM orders WHERE order_id=%s", (order_id,))


@pytest.fixture
def key(write_scope):
    make_key, _ = write_scope
    return lambda: make_key(uuid.uuid4().hex)


@pytest.fixture
def order_factory(test_pool, write_scope):
    _, register_order = write_scope

    def create(total="250.00", status="delivered"):
        order_id = register_order(f"T{uuid.uuid4().hex}")
        with test_pool.connection() as conn:
            with conn.transaction():
                cur = conn.cursor()
                cur.execute(
                    """SELECT customer_id FROM customers
                       WHERE lower(email)=lower(%s)""",
                    ("ravi@example.com",),
                )
                customer_id = cur.fetchone()["customer_id"]
                cur.execute(
                    """INSERT INTO orders
                       (order_id, customer_id, status, total, placed_at, delivered_at)
                       VALUES (%s,%s,%s,%s,now()-interval '10 days',
                               CASE WHEN %s='delivered' THEN now()-interval '5 days' END)""",
                    (order_id, customer_id, status, total, status),
                )
                cur.execute("SELECT product_id FROM products ORDER BY product_id LIMIT 1")
                product_id = cur.fetchone()["product_id"]
                cur.execute(
                    """INSERT INTO order_items(order_id, product_id, qty, unit_price)
                       VALUES (%s,%s,1,%s)""",
                    (order_id, product_id, total),
                )
        return order_id, "ravi@example.com"

    return create


# An obvious fixed test value (40 characters), never a real secret (u5, NFR5.1).
OPERATOR_TEST_TOKEN = "test-operator-token-0123456789abcdefghij"


def _use_operator_settings(monkeypatch, mode, token):
    """Patch the settings the operator guard, middleware and status route read (u5)."""
    from app import config
    from app.operator_auth import OperatorSettings

    monkeypatch.setattr(config, "OPERATOR", OperatorSettings(mode=mode, token=token))


@pytest.fixture
def operator_on(monkeypatch):
    """Operator mode on with the test token; returns the Authorization header to send."""
    _use_operator_settings(monkeypatch, "on", OPERATOR_TEST_TOKEN)
    return {"Authorization": f"Bearer {OPERATOR_TEST_TOKEN}"}


@pytest.fixture
def operator_off(monkeypatch):
    """Operator mode off (the default); returns no header."""
    _use_operator_settings(monkeypatch, "off", None)
    return {}


@pytest.fixture
def fresh_order(order_factory):
    def create():
        order_id, email = order_factory(total="80.00")
        return order_id, email, Decimal("80.00")

    return create
