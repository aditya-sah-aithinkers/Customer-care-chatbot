-- Adds what the four MCP servers need on top of schema.sql.
-- Safe to run repeatedly: it resets only the tables it creates.

-- Refunds become a small state machine: pending -> completed | failed.
-- Existing (seeded) refunds default to 'completed'.
ALTER TABLE refunds ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'completed'
  CHECK (status IN ('pending', 'completed', 'failed'));
ALTER TABLE refunds ADD COLUMN IF NOT EXISTS gateway_ref TEXT;
ALTER TABLE refunds ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT now();

DROP TABLE IF EXISTS gateway_settings, gateway_ledger, lost_reports,
  outbox_emails, ticket_notes, store_credits CASCADE;

-- Payments server: store credit as an alternative to a cash refund.
CREATE TABLE store_credits (
  credit_id SERIAL PRIMARY KEY,
  order_id TEXT NOT NULL REFERENCES orders,
  customer_id INT NOT NULL REFERENCES customers,
  amount NUMERIC(10,2) NOT NULL CHECK (amount > 0),
  reason TEXT,
  idempotency_key TEXT UNIQUE NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Mock payment gateway: its own "external" state, plus a switch to make it misbehave.
CREATE TABLE gateway_settings (
  id INT PRIMARY KEY CHECK (id = 1),
  mode TEXT NOT NULL DEFAULT 'ok'
    CHECK (mode IN ('ok', 'reject', 'timeout_after', 'timeout_before'))
);
INSERT INTO gateway_settings (id, mode) VALUES (1, 'ok');

CREATE TABLE gateway_ledger (
  idempotency_key TEXT PRIMARY KEY,
  order_id TEXT,
  amount NUMERIC(10,2) NOT NULL,
  gateway_ref TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Shipping server: reports for packages that never arrived.
CREATE TABLE lost_reports (
  report_id SERIAL PRIMARY KEY,
  order_id TEXT NOT NULL REFERENCES orders,
  details TEXT,
  reason TEXT,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
  created_at TIMESTAMPTZ DEFAULT now()
);
CREATE UNIQUE INDEX one_open_lost_report_per_order ON lost_reports (order_id) WHERE status = 'open';

-- Tickets server.
CREATE TABLE ticket_notes (
  note_id SERIAL PRIMARY KEY,
  escalation_id INT NOT NULL REFERENCES escalations ON DELETE CASCADE,
  author TEXT NOT NULL,
  note TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE outbox_emails (
  email_id SERIAL PRIMARY KEY,
  to_email TEXT NOT NULL,
  subject TEXT NOT NULL,
  body TEXT NOT NULL,
  order_id TEXT,
  status TEXT NOT NULL DEFAULT 'queued',
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX ON refunds (order_id);
CREATE INDEX ON outbox_emails (to_email, created_at);
