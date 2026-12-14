"""Helpers for the session tests (u4): a fake clock and stored chat turns in shop_test."""

import uuid
from datetime import UTC, datetime

import pytest

DAY = 24 * 60 * 60


class FakeClock:
    """A `now` function for expiry tests: no sleeps, time moves only when told to."""

    def __init__(self, start=None):
        self.value = float(start if start is not None else datetime.now(UTC).timestamp())

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


def insert_turns(conn, session_id, email, turns, created_at=None):
    """Store chat turns. Each turn is (user, reply) or (user, reply, email)."""
    created_at = created_at or datetime.now(UTC)
    for turn in turns:
        user, reply, turn_email = (*turn, email) if len(turn) == 2 else turn
        conn.execute(
            "INSERT INTO chat_turns "
            "(session_id, customer_email, user_message, assistant_reply, created_at) "
            "VALUES (%s, %s, %s, %s, %s)",
            (session_id, turn_email, user, reply, created_at),
        )
    conn.commit()


@pytest.fixture
def session_ids(test_pool):
    """Hands out fresh session ids and deletes their chat_turns rows after the test."""
    made = []

    def new():
        made.append(uuid.uuid4().hex)
        return made[-1]

    yield new
    with test_pool.connection() as conn:
        conn.execute("DELETE FROM chat_turns WHERE session_id = ANY(%s)", (made,))
        conn.commit()
