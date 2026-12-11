"""
Seed the shop database.

Usage (from project root, venv active, Postgres running):
    python db/seed.py              # applies db/schema.sql (drops tables!), then seeds
    python db/seed.py --no-schema  # keeps schema, only truncates and reseeds

Random data is deterministic (fixed seed), so every run gives the same dataset.
Edge-case orders have fixed IDs (E1001...) so tests and evals can reference them.
"""

import argparse
import os
import random
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from faker import Faker

# seed.py runs as a script, is imported by init_db.py and is loaded from a file path by the
# tests, so its sibling data module is found through its own folder.
_DB_DIR = Path(__file__).resolve().parent
if str(_DB_DIR) not in sys.path:
    sys.path.append(str(_DB_DIR))

from seed_data import (  # noqa: E402
    CARRIERS,
    EDGE_CASE_SUMMARY,
    EDGE_CUSTOMERS,
    EDGE_ORDERS,
    PAY_METHODS,
    PRODUCTS,
)

_ROOT = Path(__file__).resolve().parents[1]
for _env_path in (_ROOT / ".env", _ROOT.parent / ".env"):
    if _env_path.exists():
        load_dotenv(_env_path)
        break
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://support:support@localhost:5432/shop")

NOW = datetime.now(UTC)
N_RANDOM_CUSTOMERS = 200
N_RANDOM_ORDERS = 500

random.seed(42)
fake = Faker()
Faker.seed(42)


def ago(days=0, hours=0):
    return NOW - timedelta(days=days, hours=hours)


class Seeder:
    def __init__(self, cur):
        self.cur = cur
        self.products = {}  # name -> (id, Decimal price)
        self.customers = {}  # email -> id
        self.random_customer_ids = []
        self.counts = dict(customers=0, orders=0, refunds=0, shipments=0)

    # ---------- products / customers ----------
    def seed_products(self):
        for name, price, returnable in PRODUCTS:
            self.cur.execute(
                "INSERT INTO products(name, price, returnable) "
                "VALUES (%s,%s,%s) RETURNING product_id",
                (name, Decimal(price), returnable),
            )
            self.products[name] = (self.cur.fetchone()[0], Decimal(price))

    def add_customer(self, email, name):
        self.cur.execute(
            "INSERT INTO customers(email, name, created_at) "
            "VALUES (%s,%s,%s) RETURNING customer_id",
            (email, name, ago(days=random.randint(60, 700))),
        )
        cid = self.cur.fetchone()[0]
        self.customers[email] = cid
        self.counts["customers"] += 1
        return cid

    # ---------- orders ----------
    def add_order(
        self,
        order_id,
        customer_id,
        items,
        status,
        placed_at,
        delivered_at=None,
        shipment=None,
        refunds=(),
    ):
        """items: list of (product_name, qty). refunds: list of (amount_str, reason)."""
        total = Decimal("0")
        rows = []
        for name, qty in items:
            pid, price = self.products[name]
            total += price * qty
            rows.append((order_id, pid, qty, price))

        self.cur.execute(
            "INSERT INTO orders(order_id, customer_id, status, total, placed_at, delivered_at)"
            " VALUES (%s,%s,%s,%s,%s,%s)",
            (order_id, customer_id, status, total, placed_at, delivered_at),
        )
        self.cur.executemany(
            "INSERT INTO order_items(order_id, product_id, qty, unit_price) VALUES (%s,%s,%s,%s)",
            rows,
        )
        self.cur.execute(
            "INSERT INTO payments(order_id, amount, method, paid_at) VALUES (%s,%s,%s,%s)",
            (order_id, total, random.choice(PAY_METHODS), placed_at),
        )
        if shipment is None and status in ("shipped", "delivered"):
            shipment = dict(
                carrier=random.choice(CARRIERS),
                last_event="Delivered" if status == "delivered" else "In transit",
                eta=(delivered_at or ago(days=-random.randint(1, 4))).date(),
            )
        if shipment:
            self.cur.execute(
                "INSERT INTO shipments(order_id, carrier, tracking_no, last_event, eta)"
                " VALUES (%s,%s,%s,%s,%s)",
                (
                    order_id,
                    shipment["carrier"],
                    f"TRK{random.randint(10**9, 10**10 - 1)}",
                    shipment["last_event"],
                    shipment["eta"],
                ),
            )
            self.counts["shipments"] += 1
        for n, (amount, reason) in enumerate(refunds, start=1):
            self.cur.execute(
                "INSERT INTO refunds(order_id, amount, reason, idempotency_key, created_at)"
                " VALUES (%s,%s,%s,%s,%s)",
                (order_id, Decimal(amount), reason, f"seed-{order_id}-{n}", NOW),
            )
            self.counts["refunds"] += 1
        self.counts["orders"] += 1
        return total

    # ---------- random bulk data ----------
    def seed_random_customers(self):
        for _ in range(N_RANDOM_CUSTOMERS):
            cid = self.add_customer(fake.unique.email(), fake.name())
            self.random_customer_ids.append(cid)

    def seed_random_orders(self):
        names = list(self.products)
        for i in range(N_RANDOM_ORDERS):
            order_id = f"A{2000 + i}"
            cid = random.choice(self.random_customer_ids)
            items = [(n, random.randint(1, 3)) for n in random.sample(names, random.randint(1, 3))]
            status = random.choices(
                ["delivered", "shipped", "processing", "cancelled"], weights=[60, 20, 12, 8]
            )[0]

            delivered_at = None
            refunds = ()
            if status == "delivered":
                placed = ago(days=random.randint(10, 90))
                delivered_at = placed + timedelta(days=random.randint(2, 7))
                if random.random() < 0.06:  # a few already partially refunded
                    refunds = [
                        (str(Decimal(random.randint(500, 2500)) / 100), "seeded partial refund")
                    ]
            elif status == "shipped":
                placed = ago(days=random.randint(1, 6))
            elif status == "processing":
                placed = ago(days=random.randint(0, 2))
            else:
                placed = ago(days=random.randint(1, 30))

            total = sum(self.products[n][1] * q for n, q in items)
            if refunds and Decimal(refunds[0][0]) >= total:
                refunds = ()  # never refund more than the order total
            self.add_order(order_id, cid, items, status, placed, delivered_at, refunds=refunds)

    # ---------- deterministic edge cases ----------
    def seed_edge_cases(self):
        """Write the fixed-ID orders (seed_data.EDGE_ORDERS) in their listed order."""
        owners = {
            email.split("@")[0]: self.add_customer(email, name) for email, name in EDGE_CUSTOMERS
        }
        for case in EDGE_ORDERS:
            customer_id = owners[case["customer"]]
            if "exact_total" in case:
                self._add_exact_total_order(
                    case["order_id"], customer_id, Decimal(case["exact_total"])
                )
                continue
            shipment = case.get("shipment")
            if shipment is not None:
                shipment = dict(
                    carrier=shipment["carrier"],
                    last_event=shipment["last_event"],
                    eta=(NOW - timedelta(days=shipment["eta_days"])).date(),
                )
            self.add_order(
                case["order_id"],
                customer_id,
                case["items"],
                case["status"],
                ago(**case["placed"]),
                ago(**case["delivered"]) if "delivered" in case else None,
                shipment=shipment,
                refunds=case.get("refunds", ()),
            )

    def _add_exact_total_order(self, order_id, customer_id, total):
        """Boundary fixture: order whose total is exactly `total`, with one synthetic line."""
        pid, _ = self.products["Notebook"]
        self.cur.execute(
            "INSERT INTO orders(order_id, customer_id, status, total, placed_at, delivered_at)"
            " VALUES (%s,%s,'delivered',%s,%s,%s)",
            (order_id, customer_id, total, ago(days=5), ago(days=3)),
        )
        self.cur.execute(
            "INSERT INTO order_items(order_id, product_id, qty, unit_price) VALUES (%s,%s,%s,%s)",
            (order_id, pid, 1, total),
        )
        self.cur.execute(
            "INSERT INTO payments(order_id, amount, method) VALUES (%s,%s,'card')",
            (order_id, total),
        )
        self.cur.execute(
            "INSERT INTO shipments(order_id, carrier, tracking_no, last_event, eta)"
            " VALUES (%s,'UPS',%s,'Delivered',%s)",
            (order_id, f"TRK{random.randint(10**9, 10**10 - 1)}", ago(days=3).date()),
        )
        self.counts["orders"] += 1
        self.counts["shipments"] += 1


def seed(database_url, apply_schema=True):
    random.seed(42)
    Faker.seed(42)
    fake.unique.clear()

    with psycopg.connect(database_url) as conn:
        with conn.cursor() as cur:
            if apply_schema:
                cur.execute((Path(__file__).parent / "schema.sql").read_text())
            else:
                cur.execute(
                    "TRUNCATE audit_log, escalations, refunds, shipments, payments,"
                    " order_items, orders, products, customers RESTART IDENTITY CASCADE"
                )

            s = Seeder(cur)
            s.seed_products()
            s.seed_random_customers()
            s.seed_random_orders()
            s.seed_edge_cases()
        conn.commit()

    print("Seeded:", s.counts)
    print("\nEdge-case orders:")
    for oid, what in EDGE_CASE_SUMMARY:
        print(f"  {oid}  {what}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--no-schema",
        action="store_true",
        help="don't re-apply schema.sql; just truncate and reseed",
    )
    args = parser.parse_args()
    seed(DATABASE_URL, apply_schema=not args.no_schema)


if __name__ == "__main__":
    main()
