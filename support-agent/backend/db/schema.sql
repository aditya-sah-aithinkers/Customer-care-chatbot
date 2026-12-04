DROP TABLE IF EXISTS audit_log, escalations, refunds, shipments, payments,
  order_items, orders, products, customers CASCADE;

CREATE TABLE customers (
  customer_id SERIAL PRIMARY KEY,
  email TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE products (
  product_id SERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  price NUMERIC(10,2) NOT NULL,
  returnable BOOLEAN DEFAULT TRUE   -- e.g. final-sale items
);

CREATE TABLE orders (
  order_id TEXT PRIMARY KEY,
  customer_id INT REFERENCES customers,
  status TEXT NOT NULL CHECK (status IN
    ('processing','shipped','delivered','cancelled')),
  total NUMERIC(10,2) NOT NULL,
  placed_at TIMESTAMPTZ NOT NULL,
  delivered_at TIMESTAMPTZ
);

CREATE TABLE order_items (
  order_id TEXT REFERENCES orders,
  product_id INT REFERENCES products,
  qty INT NOT NULL,
  unit_price NUMERIC(10,2) NOT NULL,
  PRIMARY KEY (order_id, product_id)
);

CREATE TABLE payments (
  payment_id SERIAL PRIMARY KEY,
  order_id TEXT REFERENCES orders,
  amount NUMERIC(10,2) NOT NULL,
  method TEXT,
  paid_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE shipments (
  shipment_id SERIAL PRIMARY KEY,
  order_id TEXT REFERENCES orders,
  carrier TEXT,
  tracking_no TEXT,
  last_event TEXT,
  eta DATE
);

CREATE TABLE refunds (
  refund_id SERIAL PRIMARY KEY,
  order_id TEXT REFERENCES orders,
  amount NUMERIC(10,2) NOT NULL CHECK (amount > 0),
  reason TEXT,
  idempotency_key TEXT UNIQUE NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE escalations (
  escalation_id SERIAL PRIMARY KEY,
  order_id TEXT,
  customer_email TEXT,
  summary TEXT NOT NULL,
  priority TEXT DEFAULT 'normal',
  status TEXT DEFAULT 'open',
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE audit_log (
  audit_id BIGSERIAL PRIMARY KEY,
  tool TEXT NOT NULL,
  customer_email TEXT,
  order_id TEXT,
  args JSONB,
  outcome TEXT NOT NULL,      -- 'ok' | 'denied' | 'error'
  detail TEXT,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX ON orders(customer_id);
CREATE INDEX ON audit_log(order_id);