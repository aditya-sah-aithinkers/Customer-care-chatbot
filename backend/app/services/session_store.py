"""Chat sessions in memory, restored from stored turns after a restart (FR6.3), with
bounded LRU eviction, 24-hour expiry and best-effort turn persistence (FR5.5)."""

from __future__ import annotations

import asyncio
import inspect
import logging
import threading
import time
import uuid

from agent.summary_facts import SummaryFacts

log = logging.getLogger(__name__)

SESSION_TTL_SECONDS = 24 * 60 * 60
PAST_MESSAGES = 10


def _short(session_id: str) -> str:
    return session_id[:8]  # never log a full session id: it is the credential (NFR5.1)


def _error(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"


class SessionNotFound(Exception):
    """Unknown, expired or ambiguous session; `reason` is for the log only (BR3.5)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class HistoryUnavailable(Exception):
    """The stored turns could not be read; the caller answers 503 (BR3.7)."""


def _timestamp(value) -> float:
    return value.timestamp() if hasattr(value, "timestamp") else float(value)


class SessionStore:
    """Stores active chat orchestrators per session ID with bounded memory."""

    def __init__(self, max_sessions: int = 200):
        self.max_sessions = max_sessions
        self._sessions: dict[str, dict] = {}
        self._rebuilding: dict[str, list] = {}  # id -> [asyncio.Lock, users]
        self._guard = threading.Lock()  # the short mutex around _rebuilding
        self._table_missing_logged = False

    def _add(self, session_id: str, email: str, used: float, **extra) -> dict:
        if len(self._sessions) >= self.max_sessions:
            oldest = min(self._sessions, key=lambda k: self._sessions[k]["used"])
            self._sessions.pop(oldest, None)
        chat = {"email": email, "agent": None, "lock": asyncio.Lock(), "used": used}
        chat.update({"origin": "started", "summary": None, "past_messages": []}, **extra)
        self._sessions[session_id] = chat
        return chat

    def create(self, email: str) -> str:
        session_id = uuid.uuid4().hex
        self._add(session_id, email, time.time())
        return session_id

    def get(self, session_id: str) -> dict | None:
        return self._sessions.get(session_id)

    def any_busy(self) -> bool:
        return any(chat["lock"].locked() for chat in self._sessions.values())

    def clear(self) -> int:
        count = len(self._sessions)
        self._sessions.clear()
        return count

    def _refuse(self, session_id: str, reason: str) -> SessionNotFound:
        self._sessions.pop(session_id, None)
        log.info(
            "component=session_store event=session_not_found reason=%s session=%s",
            reason,
            _short(session_id),
        )
        return SessionNotFound(reason)

    async def get_or_rebuild(self, session_id: str, load_turns_fn, now=time.time) -> dict:
        """The live session, or one rebuilt once from its stored turns (BR3.1-BR3.4, BR3.6).

        load_turns_fn(session_id) returns the stored turns (or an awaitable of them).
        Raises SessionNotFound (404) or HistoryUnavailable (503).
        """
        chat = self._sessions.get(session_id)
        if chat is not None:
            if now() - chat["used"] > SESSION_TTL_SECONDS:
                raise self._refuse(session_id, "expired")
            return chat
        with self._guard:
            entry = self._rebuilding.setdefault(session_id, [asyncio.Lock(), 0])
            entry[1] += 1
        try:
            async with entry[0]:  # a second first message waits, then uses the same session
                chat = self._sessions.get(session_id)
                return (
                    chat
                    if chat is not None
                    else await self._rebuild(session_id, load_turns_fn, now)
                )
        finally:
            with self._guard:
                entry[1] -= 1
                if entry[1] == 0:
                    self._rebuilding.pop(session_id, None)

    async def _rebuild(self, session_id: str, load_turns_fn, now) -> dict:
        try:
            turns = load_turns_fn(session_id)
            if inspect.isawaitable(turns):
                turns = await turns
        except Exception as exc:
            log.warning(
                "component=session_store event=rebuild_failed session=%s error=%s",
                _short(session_id),
                _error(exc),
            )
            raise HistoryUnavailable() from exc
        if not turns:
            raise self._refuse(session_id, "unknown")
        if now() - max(_timestamp(t["created_at"]) for t in turns) > SESSION_TTL_SECONDS:
            raise self._refuse(session_id, "expired")
        emails = {str(t["customer_email"]).strip().lower() for t in turns}
        if len(emails) != 1:
            raise self._refuse(session_id, "mixed_emails")
        summary = SummaryFacts()
        summary.fold_turns(turns)
        past = [t["user_message"] for t in turns][-PAST_MESSAGES:]
        chat = self._add(
            session_id, emails.pop(), now(), origin="rebuilt", summary=summary, past_messages=past
        )
        log.info(
            "component=session_store event=rebuilt session=%s turns=%d",
            _short(session_id),
            len(turns),
        )
        return chat

    def persist_turn_best_effort(
        self, db_connect_fn, session_id: str, email: str, user_text: str, reply: str
    ) -> None:
        """Store one turn; a failure is logged and never stops the reply (BR4.2)."""
        try:
            with db_connect_fn() as conn:
                if not conn.execute("SELECT to_regclass('chat_turns') AS t").fetchone()["t"]:
                    if not self._table_missing_logged:
                        self._table_missing_logged = True
                        log.warning("component=session_store event=turns_table_missing")
                    return
                conn.execute(
                    "INSERT INTO chat_turns "
                    "(session_id, customer_email, user_message, assistant_reply) "
                    "VALUES (%s, %s, %s, %s)",
                    (session_id, email, user_text, reply),
                )
                conn.commit()
        except Exception as exc:
            log.warning(
                "component=session_store event=persist_failed session=%s error=%s",
                _short(session_id),
                _error(exc),
            )
