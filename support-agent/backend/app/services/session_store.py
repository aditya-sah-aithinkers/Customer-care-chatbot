"""Chat session store with bounded LRU eviction and optional Postgres audit persistence."""
from __future__ import annotations

import asyncio
import time
import uuid


class SessionStore:
    """Stores active chat orchestrators per session ID with bounded memory."""

    def __init__(self, max_sessions: int = 200):
        self.max_sessions = max_sessions
        self._sessions: dict[str, dict] = {}

    def create(self, email: str) -> str:
        if len(self._sessions) >= self.max_sessions:
            oldest = min(self._sessions, key=lambda k: self._sessions[k]["used"])
            self._sessions.pop(oldest, None)
        session_id = uuid.uuid4().hex
        self._sessions[session_id] = {
            "email": email,
            "agent": None,
            "lock": asyncio.Lock(),
            "used": time.time(),
        }
        return session_id

    def get(self, session_id: str) -> dict | None:
        return self._sessions.get(session_id)

    def any_busy(self) -> bool:
        return any(chat["lock"].locked() for chat in self._sessions.values())

    def clear(self) -> int:
        count = len(self._sessions)
        self._sessions.clear()
        return count

    @staticmethod
    def persist_turn_best_effort(db_connect_fn, session_id: str, email: str, user_text: str, reply: str) -> None:
        """Persist turn transcript if chat_sessions table exists (safe no-op otherwise)."""
        try:
            with db_connect_fn() as conn:
                if not conn.execute("SELECT to_regclass('chat_turns') AS t").fetchone()["t"]:
                    return
                conn.execute(
                    "INSERT INTO chat_turns (session_id, customer_email, user_message, assistant_reply) "
                    "VALUES (%s, %s, %s, %s)",
                    (session_id, email, user_text, reply),
                )
                conn.commit()
        except Exception:
            pass
