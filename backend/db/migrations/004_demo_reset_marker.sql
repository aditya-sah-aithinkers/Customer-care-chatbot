-- When the demo data was last reset (seed + migrations).
-- The UI's database viewer marks rows created or changed after this time as "changed since reset".
-- Migrations run on every reset, so this is refreshed each time.

CREATE TABLE IF NOT EXISTS demo_meta (
  id INT PRIMARY KEY CHECK (id = 1),
  reset_at TIMESTAMPTZ NOT NULL
);

INSERT INTO demo_meta (id, reset_at) VALUES (1, now())
ON CONFLICT (id) DO UPDATE SET reset_at = EXCLUDED.reset_at;
