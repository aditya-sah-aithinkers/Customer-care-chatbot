"""The chat route with sessions that outlive a restart (u4: FR5.5, FR6.3; BR3.5, BR3.7,
BR4.1-BR4.3; NFR5.1, NFR5.3, NFR9.1-NFR9.3, NFR9.5).

The chat router runs on its own with the scripted LLM, fake tools and shop_test for the
stored turns. Triage is off and the checker runs its code checks, so each script lists only
the policy agent's answers.
"""

import asyncio
import json
import logging
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from scripted import make_llm, msg_text, msg_tools
from session_helpers import insert_turns

from agent.orchestrator import SupportOrchestrator
from app.api import admin, chat
from app.schemas import HISTORY_UNAVAILABLE_MESSAGE
from app.services.session_store import SessionStore

EMAIL = "ravi@example.com"
REFUND_TEXT = ("refund order E10042", "Your refund of 25.00 on order E10042 is complete.")
NOT_FOUND = {
    "detail": {
        "code": "SESSION_NOT_FOUND",
        "message": "This conversation has ended. Start a new one.",
    }
}
RESULTS = {
    "issue_refund": {
        "success": True,
        "refund_id": 3,
        "order_id": "E10042",
        "refunded": "25.00",
        "status": "completed",
    },
    "get_refund_status": {
        "success": True,
        "refund_id": 3,
        "order_id": "E10042",
        "refunded": "25.00",
        "status": "completed",
    },
    "create_escalation": {"success": True, "escalation_id": 7, "status": "open"},
}


class ShopTools:
    """Fixed refund and ticket results for order E10042 (no MCP server starts)."""

    server_of = {name: "payments" for name in RESULTS}

    def openai_tools(self):
        return []

    def prepare_args(self, name, args, session_id, customer_email):
        return dict(args)

    async def call(self, name, arguments):
        return RESULTS[name]


class FakeManager:
    server_status = {"knowledge": "up"}

    async def restart(self):
        pass


async def fake_run_command(*args):
    return f"ran {args[0]}\n"


@pytest.fixture
def api(monkeypatch, test_pool, operator_on):
    state = SimpleNamespace(store=SessionStore(), llm=make_llm([]), started=[])
    monkeypatch.setattr(chat, "session_store", state.store)
    monkeypatch.setattr(chat, "agent_tools", ShopTools())
    monkeypatch.setattr(chat, "get_llm", lambda: state.llm)
    monkeypatch.setattr(chat, "AGENT_CHECKER", "code")
    monkeypatch.setattr(chat, "AGENT_TRIAGE", "off")
    # Reset runs too: same session store; scripts and MCP restart are stubbed (as in u3)
    monkeypatch.setattr(admin, "session_store", state.store)
    monkeypatch.setattr(admin, "manager", FakeManager())
    monkeypatch.setattr(admin, "run_command", fake_run_command)
    app = FastAPI()
    app.include_router(chat.router)
    app.include_router(admin.router)
    state.client = TestClient(app, headers=operator_on)  # Reset is an operator route (u5)

    def start():
        sid = state.client.post("/api/chat/start", json={"email": EMAIL}).json()["session_id"]
        state.started.append(sid)
        return sid

    state.start = start
    yield state
    with test_pool.connection() as conn:
        conn.execute("DELETE FROM chat_turns WHERE session_id = ANY(%s)", (state.started,))
        conn.commit()


def send(state, session_id, message):
    response = state.client.post(
        "/api/chat/stream", json={"session_id": session_id, "message": message}
    )
    events = [
        json.loads(line[len("data: ") :])
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]
    return response, events


def all_logs(caplog):
    return [r.getMessage() for r in caplog.records]


def test_conversation_survives_a_restart(api, caplog):
    caplog.set_level(logging.INFO)
    api.llm = make_llm(
        [
            msg_tools(
                ("issue_refund", {"order_id": "E10042", "amount": 25.0}),
                ("create_escalation", {"order_id": "E10042", "summary": "refund"}),
            ),
            msg_text("Your refund of 25.00 for order E10042 is complete. Your ticket is 7."),
            msg_tools(("get_refund_status", {"refund_id": 3})),
            msg_text("Yes: your refund of 25.00 for order E10042 is complete."),
        ]
    )
    sid = api.start()
    _, events = send(api, sid, "refund order E10042")
    assert events[-1]["type"] == "reply" and events[-1]["stopped"] == "final", events[-1]

    assert api.store.clear() == 1  # the backend restarts: every session leaves memory
    response, events = send(api, sid, "is my refund done?")
    assert response.status_code == 200
    reply = events[-1]
    assert reply["type"] == "reply" and reply["stopped"] == "final", reply
    assert "25.00" in reply["text"]
    first_after_restart = api.llm.client.requests[2]["messages"]
    summary = first_after_restart[1]["content"]
    assert first_after_restart[1]["role"] == "system"
    assert "E10042" in summary and "25.00" in summary and "Ticket 7" in summary
    assert api.store.get(sid)["origin"] == "rebuilt"
    assert not [line for line in all_logs(caplog) if sid in line]  # NFR5.1


def test_unknown_expired_and_mixed_sessions_get_the_same_404(api, test_pool, session_ids):
    unknown, expired, mixed = session_ids(), session_ids(), session_ids()
    with test_pool.connection() as conn:
        old = datetime.now(UTC) - timedelta(hours=25)
        insert_turns(conn, expired, EMAIL, [("hello", "hi")], created_at=old)
        insert_turns(conn, mixed, EMAIL, [("a", "b"), ("c", "d", "mina@example.com")])
    bodies = []
    for sid in (unknown, expired, mixed):
        response, events = send(api, sid, "hello again")
        assert response.status_code == 404 and events == []
        bodies.append(response.json())
    assert bodies == [NOT_FOUND] * 3
    assert api.llm.client.requests == []


def test_unreadable_history_gives_503(api, monkeypatch, caplog):
    caplog.set_level(logging.INFO)

    def broken(_connect, _sid):
        raise ConnectionError("database is down")

    sid = api.start()
    api.store.clear()
    monkeypatch.setattr(chat, "load_turns", broken)
    response, _ = send(api, sid, "hello")
    assert response.status_code == 503
    assert response.json() == {"detail": HISTORY_UNAVAILABLE_MESSAGE}
    assert any("event=rebuild_failed" in line for line in all_logs(caplog))
    assert api.store.get(sid) is None  # nothing kept: the next message tries again


def test_failing_turn_save_still_delivers_the_reply(api, monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    api.llm = make_llm([msg_text("Hello! How can I help?")])
    sid = api.start()

    def broken_connect():
        raise ConnectionError("database is down")

    monkeypatch.setattr(chat, "db_connect", broken_connect)
    _, events = send(api, sid, "hi there")
    assert events[-1]["type"] == "reply" and events[-1]["text"] == "Hello! How can I help?"
    assert any(
        line.startswith("component=session_store event=persist_failed")
        and "ConnectionError: database is down" in line
        for line in all_logs(caplog)
    )


def test_agent_exception_is_logged_and_sent_as_error_event(api, caplog):
    caplog.set_level(logging.INFO)

    class BrokenLLM:
        config = SimpleNamespace(model="broken")

        def complete(self, *args, **kwargs):
            raise RuntimeError("model client crashed")

    api.llm = BrokenLLM()
    sid = api.start()
    _, events = send(api, sid, "where is my order? secret words")
    assert events[-1] == {"type": "error", "message": "Agent failed: model client crashed"}
    lines = [line for line in all_logs(caplog) if line.startswith("component=chat")]
    assert lines == [
        f"component=chat event=turn_failed session={sid[:8]} "
        "error=RuntimeError: model client crashed"
    ]
    assert not [line for line in all_logs(caplog) if "secret words" in line]  # NFR5.5


def test_raising_observer_never_stops_the_reply(caplog):
    caplog.set_level(logging.INFO)

    async def broken_observer(event):
        raise RuntimeError("browser went away")

    llm = make_llm([msg_tools(("get_refund_status", {"refund_id": 3})), msg_text("It is done.")])
    bot = SupportOrchestrator(ShopTools(), llm, EMAIL, checker="code", triage="off")
    turn = asyncio.run(bot.handle("is my refund done?", on_event=broken_observer))
    assert turn.stopped == "final" and turn.reply == "It is done."
    lines = all_logs(caplog)
    error = "error=RuntimeError: browser went away"
    assert f"component=orchestrator event=observer_failed {error}" in lines
    assert f"component=policy_agent event=observer_failed {error}" in lines


# ------------------------------------------------- Reset clears chat history (decision 2026-12-07)


def count(test_pool, query):
    with test_pool.connection() as conn:
        return conn.execute(query).fetchone()["n"]


def test_reset_deletes_all_chat_history_and_old_sessions_end(api, test_pool, session_ids, caplog):
    caplog.set_level(logging.INFO)
    sid, other = api.start(), session_ids()
    with test_pool.connection() as conn:
        insert_turns(conn, sid, EMAIL, [REFUND_TEXT])
        insert_turns(conn, other, "mina@example.com", [("hello", "hi")])
    chunks = count(test_pool, "SELECT count(*) AS n FROM kb_chunks")

    response = api.client.post("/api/reset")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["chats_ended"] == 1
    assert body["knowledge"] == f"knowledge base unchanged: {chunks} chunks"
    assert count(test_pool, "SELECT count(*) AS n FROM chat_turns") == 0
    assert count(test_pool, "SELECT count(*) AS n FROM kb_chunks") == chunks  # u3 rule
    assert "component=reset event=step_ok step=chat_history" in all_logs(caplog)

    response, events = send(api, sid, "is my refund done?")  # the old session id
    assert response.status_code == 404 and response.json() == NOT_FOUND and events == []
    assert api.store.get(sid) is None  # not rebuilt
    assert api.llm.client.requests == []


def test_failing_history_delete_names_the_step(api, monkeypatch, caplog):
    caplog.set_level(logging.INFO)

    def broken(_connect):
        raise RuntimeError("database is down")

    monkeypatch.setattr(admin, "clear_chat_history", broken)
    response = api.client.post("/api/reset")
    assert response.status_code == 500
    assert response.json() == {"detail": "Reset failed at step chat_history: database is down"}
    failed = "component=reset event=step_failed step=chat_history"
    assert any(line.startswith(failed) for line in all_logs(caplog))


def test_history_delete_skips_a_missing_table():
    class NoTable:
        sent = []

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def execute(self, query, params=None):
            self.sent.append(query)
            return self

        def fetchone(self):
            return {"t": None}

    assert admin.clear_chat_history(NoTable) == 0
    assert not [q for q in NoTable.sent if "DELETE" in q]
