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
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from faker import Faker

_ROOT = Path(__file__).resolve().parents[1]
for _env_path in (_ROOT / ".env", _ROOT.parent / ".env"):
    if _env_path.exists():
        load_dotenv(_env_path)
        break
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://support:support@localhost:5432/shop")

NOW = datetime.now(timezone.utc)
N_RANDOM_CUSTOMERS = 200
N_RANDOM_ORDERS = 500

random.seed(42)
fake = Faker()
Faker.seed(42)

# (name, price, returnable)
PRODUCTS = [
    ("Running shoes", "59.99", True),
    ("Headphones", "149.00", True),
    ("Water bottle", "19.99", True),
    ("Backpack", "45.00", True),
    ("T-shirt", "15.00", True),
    ("Yoga mat", "29.50", True),
    ("Bluetooth speaker", "79.00", True),
    ("Desk lamp", "34.99", True),
    ("Phone case", "12.99", True),
    ("Smart watch", "199.00", True),
    ("Hoodie", "49.00", True),
    ("Coffee mug", "9.99", True),
    ("Laptop stand", "39.00", True),
    ("Wireless mouse", "24.99", True),
    ("Keyboard", "89.00", True),
    ("Sunglasses", "64.00", True),
    ("Notebook", "6.50", True),
    ("Jeans", "55.00", True),
    ("Sneakers", "75.00", True),
    ("Gift card", "50.00", False),            # final sale
    ("Custom engraved bottle", "35.00", False),  # final sale
    ("Clearance jacket", "40.00", False),     # final sale
]

CARRIERS = ["BlueDart", "Delhivery", "DHL", "FedEx", "UPS"]
PAY_METHODS = ["card", "upi", "paypal", "cod"]


def ago(days=0, hours=0):
    return NOW - timedelta(days=days, hours=hours)


class Seeder:
    def __init__(self, cur):
        self.cur = cur
        self.products = {}   # name -> (id, Decimal price)
        self.customers = {}  # email -> id
        self.random_customer_ids = []
        self.counts = dict(customers=0, orders=0, refunds=0, shipments=0)

    # ---------- products / customers ----------
    def seed_products(self):
        for name, price, returnable in PRODUCTS:
            self.cur.execute(
                "INSERT INTO products(name, price, returnable) VALUES (%s,%s,%s) RETURNING product_id",
                (name, Decimal(price), returnable),
            )
            self.products[name] = (self.cur.fetchone()[0], Decimal(price))

    def add_customer(self, email, name):
        self.cur.execute(
            "INSERT INTO customers(email, name, created_at) VALUES (%s,%s,%s) RETURNING customer_id",
            (email, name, ago(days=random.randint(60, 700))),
        )
        cid = self.cur.fetchone()[0]
        self.customers[email] = cid
        self.counts["customers"] += 1
        return cid

    # ---------- orders ----------
    def add_order(self, order_id, customer_id, items, status, placed_at,
                  delivered_at=None, shipment=None, refunds=()):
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
                (order_id, shipment["carrier"],
                 f"TRK{random.randint(10**9, 10**10 - 1)}",
                 shipment["last_event"], shipment["eta"]),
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
                    refunds = [(str(Decimal(random.randint(500, 2500)) / 100), "seeded partial refund")]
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
        ravi = self.add_customer("ravi@example.com", "Ravi Kumar")
        mina = self.add_customer("mina@example.com", "Mina Patel")
        john = self.add_customer("john@example.com", "John Smith")
        sara = self.add_customer("sara@example.com", "Sara Ali")
        lena = self.add_customer("lena@example.com", "Lena Fischer")
        omar = self.add_customer("omar@example.com", "Omar Haddad")

        # E1001 happy path: delivered 5 days ago, small amount
        self.add_order("E1001", ravi, [("Running shoes", 1)], "delivered",
                       ago(days=10), ago(days=5))

        # E1002 over the auto-refund limit (149 > 100) -> NEEDS_HUMAN
        self.add_order("E1002", mina, [("Headphones", 1)], "delivered",
                       ago(days=12), ago(days=8))

        # E1003 not delivered yet (shipped, on schedule) -> NOT_DELIVERED
        self.add_order("E1003", john, [("Water bottle", 1)], "shipped", ago(days=3),
                       shipment=dict(carrier="DHL", last_event="In transit",
                                     eta=(NOW + timedelta(days=2)).date()))

        # E1004 return window expired (delivered 55 days ago) -> WINDOW_EXPIRED
        self.add_order("E1004", sara, [("Backpack", 1)], "delivered",
                       ago(days=60), ago(days=55))

        # E1005 still processing -> cancel_order allowed, refund not
        self.add_order("E1005", ravi, [("T-shirt", 1)], "processing", ago(days=1))

        # E1006 final-sale item (returnable = false). NOTE: add a returnable check
        # to issue_refund / policy.py, the first version does not enforce it yet.
        self.add_order("E1006", lena, [("Gift card", 1)], "delivered",
                       ago(days=6), ago(days=4))

        # E1007 partially refunded: total 84.48, 60.00 already refunded -> 24.48 left
        self.add_order("E1007", omar, [("Jeans", 1), ("Coffee mug", 1), ("Notebook", 1),
                                       ("Phone case", 1)], "delivered",
                       ago(days=15), ago(days=10),
                       refunds=[("60.00", "seeded partial refund")])

        # E1008 fully refunded already -> EXCEEDS_BALANCE for any amount
        self.add_order("E1008", mina, [("Yoga mat", 1)], "delivered",
                       ago(days=9), ago(days=6),
                       refunds=[("29.50", "seeded full refund")])

        # E1009 last day of the window (delivered exactly 30 days ago) -> still allowed
        self.add_order("E1009", john, [("Hoodie", 1)], "delivered",
                       ago(days=36), ago(days=29, hours=12))

        # E1010 exactly at the limit (total 100.00): refund of 100.00 allowed, 100.01 is not
        self._add_exact_total_order("E1010", sara, Decimal("100.00"))

        # E1011 cancelled order -> NOT_DELIVERED
        self.add_order("E1011", omar, [("Keyboard", 1)], "cancelled", ago(days=7))

        # E1012 multi-item order, 3 items, total 269.50: full refund needs a human,
        # a partial refund of <= 100 is fine
        self.add_order("E1012", lena, [("Smart watch", 1), ("Sunglasses", 1), ("Notebook", 1)],
                       "delivered", ago(days=14), ago(days=9))

        # E1013 delayed shipment: shipped 12 days ago, ETA in the past -> escalate / apologise
        self.add_order("E1013", mina, [("Bluetooth speaker", 1)], "shipped", ago(days=12),
                       shipment=dict(carrier="Delhivery", last_event="Delayed: weather",
                                     eta=(NOW - timedelta(days=5)).date()))

        # E1014 lost package: shipped 20 days ago, exception event -> escalate
        self.add_order("E1014", john, [("Laptop stand", 1)], "shipped", ago(days=20),
                       shipment=dict(carrier="FedEx", last_event="Exception: package lost",
                                     eta=(NOW - timedelta(days=10)).date()))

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
    for oid, what in [
        ("E1001", "happy path, delivered 5d ago, $59.99 (ravi)"),
        ("E1002", "over limit $149 (mina)"),
        ("E1003", "shipped, not delivered (john)"),
        ("E1004", "window expired, 55d (sara)"),
        ("E1005", "processing, cancellable (ravi)"),
        ("E1006", "final-sale gift card (lena)"),
        ("E1007", "partially refunded, $24.48 left (omar)"),
        ("E1008", "already fully refunded (mina)"),
        ("E1009", "last day of window, 30d (john)"),
        ("E1010", "exactly $100.00 limit boundary (sara)"),
        ("E1011", "cancelled order (omar)"),
        ("E1012", "multi-item $269.50 (lena)"),
        ("E1013", "delayed shipment (mina)"),
        ("E1014", "lost package (john)"),
    ]:
        print(f"  {oid}  {what}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-schema", action="store_true",
                        help="don't re-apply schema.sql; just truncate and reseed")
    args = parser.parse_args()
    seed(DATABASE_URL, apply_schema=not args.no_schema)


if __name__ == "__main__":
    main()
