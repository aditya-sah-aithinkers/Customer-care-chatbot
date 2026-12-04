-- Persist customer chat turns for auditability and session recovery.

CREATE TABLE IF NOT EXISTS chat_turns (
  turn_id BIGSERIAL PRIMARY KEY,
  session_id TEXT NOT NULL,
  customer_email TEXT NOT NULL,
  user_message TEXT NOT NULL,
  assistant_reply TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS chat_turns_session_idx ON chat_turns (session_id, turn_id);
