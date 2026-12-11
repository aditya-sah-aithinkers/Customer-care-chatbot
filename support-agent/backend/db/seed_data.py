"""Static seed data for db/seed.py: the product catalogue, carriers, payment methods and the
summary of the fixed edge-case orders printed after seeding.

Pure data, no randomness: the deterministic random choices stay in seed.py.
"""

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
    ("Gift card", "50.00", False),  # final sale
    ("Custom engraved bottle", "35.00", False),  # final sale
    ("Clearance jacket", "40.00", False),  # final sale
]

CARRIERS = ["BlueDart", "Delhivery", "DHL", "FedEx", "UPS"]
PAY_METHODS = ["card", "upi", "paypal", "cod"]

# Customers the edge-case orders belong to, in creation order: (email, name).
# seed.py refers to each one by the part of the email before the "@".
EDGE_CUSTOMERS = [
    ("ravi@example.com", "Ravi Kumar"),
    ("mina@example.com", "Mina Patel"),
    ("john@example.com", "John Smith"),
    ("sara@example.com", "Sara Ali"),
    ("lena@example.com", "Lena Fischer"),
    ("omar@example.com", "Omar Haddad"),
]

# Edge-case orders with fixed IDs, in creation order. "placed" and "delivered" are the
# keyword arguments of seed.ago(); a shipment's "eta_days" is how many days before the seed
# time its ETA falls (negative means in the future). An "exact_total" order is written by
# Seeder._add_exact_total_order instead of add_order.
EDGE_ORDERS = [
    # E1001 happy path: delivered 5 days ago, small amount
    dict(
        order_id="E1001",
        customer="ravi",
        items=[("Running shoes", 1)],
        status="delivered",
        placed=dict(days=10),
        delivered=dict(days=5),
    ),
    # E1002 over the auto-refund limit (149 > 100) -> NEEDS_HUMAN
    dict(
        order_id="E1002",
        customer="mina",
        items=[("Headphones", 1)],
        status="delivered",
        placed=dict(days=12),
        delivered=dict(days=8),
    ),
    # E1003 not delivered yet (shipped, on schedule) -> NOT_DELIVERED
    dict(
        order_id="E1003",
        customer="john",
        items=[("Water bottle", 1)],
        status="shipped",
        placed=dict(days=3),
        shipment=dict(carrier="DHL", last_event="In transit", eta_days=-2),
    ),
    # E1004 return window expired (delivered 55 days ago) -> WINDOW_EXPIRED
    dict(
        order_id="E1004",
        customer="sara",
        items=[("Backpack", 1)],
        status="delivered",
        placed=dict(days=60),
        delivered=dict(days=55),
    ),
    # E1005 still processing -> cancel_order allowed, refund not
    dict(
        order_id="E1005",
        customer="ravi",
        items=[("T-shirt", 1)],
        status="processing",
        placed=dict(days=1),
    ),
    # E1006 final-sale item (returnable = false). NOTE: add a returnable check
    # to issue_refund / policy.py, the first version does not enforce it yet.
    dict(
        order_id="E1006",
        customer="lena",
        items=[("Gift card", 1)],
        status="delivered",
        placed=dict(days=6),
        delivered=dict(days=4),
    ),
    # E1007 partially refunded: total 84.48, 60.00 already refunded -> 24.48 left
    dict(
        order_id="E1007",
        customer="omar",
        items=[("Jeans", 1), ("Coffee mug", 1), ("Notebook", 1), ("Phone case", 1)],
        status="delivered",
        placed=dict(days=15),
        delivered=dict(days=10),
        refunds=[("60.00", "seeded partial refund")],
    ),
    # E1008 fully refunded already -> EXCEEDS_BALANCE for any amount
    dict(
        order_id="E1008",
        customer="mina",
        items=[("Yoga mat", 1)],
        status="delivered",
        placed=dict(days=9),
        delivered=dict(days=6),
        refunds=[("29.50", "seeded full refund")],
    ),
    # E1009 last day of the window (delivered exactly 30 days ago) -> still allowed
    dict(
        order_id="E1009",
        customer="john",
        items=[("Hoodie", 1)],
        status="delivered",
        placed=dict(days=36),
        delivered=dict(days=29, hours=12),
    ),
    # E1010 exactly at the limit (total 100.00): refund of 100.00 allowed, 100.01 is not
    dict(order_id="E1010", customer="sara", exact_total="100.00"),
    # E1011 cancelled order -> NOT_DELIVERED
    dict(
        order_id="E1011",
        customer="omar",
        items=[("Keyboard", 1)],
        status="cancelled",
        placed=dict(days=7),
    ),
    # E1012 multi-item order, 3 items, total 269.50: full refund needs a human,
    # a partial refund of <= 100 is fine
    dict(
        order_id="E1012",
        customer="lena",
        items=[("Smart watch", 1), ("Sunglasses", 1), ("Notebook", 1)],
        status="delivered",
        placed=dict(days=14),
        delivered=dict(days=9),
    ),
    # E1013 delayed shipment: shipped 12 days ago, ETA in the past -> escalate / apologise
    dict(
        order_id="E1013",
        customer="mina",
        items=[("Bluetooth speaker", 1)],
        status="shipped",
        placed=dict(days=12),
        shipment=dict(carrier="Delhivery", last_event="Delayed: weather", eta_days=5),
    ),
    # E1014 lost package: shipped 20 days ago, exception event -> escalate
    dict(
        order_id="E1014",
        customer="john",
        items=[("Laptop stand", 1)],
        status="shipped",
        placed=dict(days=20),
        shipment=dict(carrier="FedEx", last_event="Exception: package lost", eta_days=10),
    ),
]

# (order_id, description) printed by seed() after the data is written
EDGE_CASE_SUMMARY = [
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
]
