"""Reading a session's stored chat turns back from Postgres (FR6.3, NFR5.4, NFR6.4)."""

from __future__ import annotations

from psycopg import errors

TURNS_QUERY = (
    "SELECT turn_id, customer_email, user_message, assistant_reply, created_at "
    "FROM chat_turns WHERE session_id = %s ORDER BY turn_id"
)


def load_turns(db_connect_fn, session_id: str) -> list[dict]:
    """Every stored turn of one session, oldest first, with one indexed query.

    A database without the chat_turns table has no stored turns. Any other failure is
    raised for the caller (a rebuild answers 503 then, not "not found").
    """
    try:
        with db_connect_fn() as conn:
            return [dict(row) for row in conn.execute(TURNS_QUERY, (session_id,)).fetchall()]
    except errors.UndefinedTable:
        return []
