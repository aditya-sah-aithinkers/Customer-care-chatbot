"""Session rebuild after a restart (u4: FR6.3; BR3.1-BR3.4, BR3.6, BR3.7, BR4.1, BR4.2;
NFR5.1, NFR5.4, NFR6.4, NFR6.6, NFR9.2, NFR9.5, NFR9.7)."""

import asyncio
import logging
import time
from datetime import UTC, datetime, timedelta

import pytest
from context_helpers import FakeTools
from psycopg import errors
from scripted import make_llm, msg_text
from session_helpers import DAY, FakeClock, insert_turns

from agent.orchestrator import SupportOrchestrator
from agent.summary_facts import SummaryFacts
from app.services.chat_turns import load_turns
from app.services.session_store import HistoryUnavailable, SessionNotFound, SessionStore

EMAIL = "ravi@example.com"
REFUND_TURN = ("refund order E10042", "Your refund of 25.00 on order E10042 is complete. Ticket 7.")

# ------------------------------------------------------------------ Step 6: orchestrator seeding


def test_orchestrator_seeds_summary_and_past_messages():
    facts = SummaryFacts()
    facts.fold_turns([{"user_message": "refund 25.00 on E10042", "assistant_reply": "Done."}])
    said = [f"message {n}" for n in range(11)] + ["refund 25.00 on E10042"]
    llm = make_llm([msg_text("You asked about 25.00 on order E10042 before.")])
    bot = SupportOrchestrator(
        FakeTools(), llm, EMAIL, checker="code", triage="off", summary=facts, past_messages=said
    )
    assert bot.past_messages == said[-10:]
    turn = asyncio.run(bot.handle("what did I ask?"))
    assert turn.stopped == "final", turn.verdicts  # the checker saw the earlier message
    first = llm.client.requests[0]["messages"]
    assert "E10042" in first[1]["content"] and "25.00" in first[1]["content"]


def test_orchestrator_without_seed_behaves_as_before():
    llm = make_llm([msg_text("You asked about 25.00 on order E10042 before.")])
    bot = SupportOrchestrator(FakeTools(), llm, EMAIL, checker="code", triage="off")
    assert bot.past_messages == [] and bot.agent.context_manager.summary == ""
    llm.client.script.append(msg_text("I can't confirm that."))
    turn = asyncio.run(bot.handle("what did I ask?"))
    assert turn.verdicts[0]["approved"] is False  # nothing backs 25.00 or E10042 now


def test_orchestrator_accepts_a_text_summary():
    bot = SupportOrchestrator(
        FakeTools(), make_llm([]), EMAIL, summary="[Earlier conversation summary]\nTicket 7"
    )
    assert "Ticket 7" in bot.agent.context_manager.summary


# ------------------------------------------------------------------ Step 7: data access


class CountingConnect:
    """Wraps the pool's connection to count the queries a loader sends."""

    def __init__(self, pool):
        self.pool, self.queries = pool, []

    def __call__(self):
        outer = self

        class Ctx:
            def __enter__(self):
                self._cm = outer.pool.connection()
                conn = self._cm.__enter__()
                real = conn.execute

                def execute(query, params=None):
                    outer.queries.append((query, params))
                    return real(query, params)

                conn.execute = execute
                return conn

            def __exit__(self, *exc):
                return self._cm.__exit__(*exc)

        return Ctx()


def loader_for(test_pool):
    return lambda sid: load_turns(test_pool.connection, sid)


def store_logs(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "app.services.session_store"]


def test_load_turns_reads_in_turn_order_with_one_bound_query(test_pool, session_ids):
    sid = session_ids()
    with test_pool.connection() as conn:
        insert_turns(conn, sid, EMAIL, [("first", "one"), ("second", "two"), ("third", "three")])
    connect = CountingConnect(test_pool)
    turns = load_turns(connect, sid)
    assert [t["user_message"] for t in turns] == ["first", "second", "third"]
    assert [t["turn_id"] for t in turns] == sorted(t["turn_id"] for t in turns)
    assert {t["customer_email"] for t in turns} == {EMAIL}
    assert len(connect.queries) == 1 and connect.queries[0][1] == (sid,)  # bound parameter
    assert load_turns(test_pool.connection, session_ids()) == []


def test_load_turns_without_the_table_finds_no_turns_but_other_errors_raise():
    class NoTable:
        def __init__(self, error):
            self.error = error

        def __enter__(self):
            raise self.error

        def __exit__(self, *exc):
            return False

    missing = errors.UndefinedTable('relation "chat_turns" does not exist')
    assert load_turns(lambda: NoTable(missing), "f" * 32) == []
    with pytest.raises(ConnectionError):
        load_turns(lambda: NoTable(ConnectionError("down")), "f" * 32)


def test_session_in_memory_is_returned():
    store = SessionStore()
    sid = store.create(EMAIL)
    chat = asyncio.run(store.get_or_rebuild(sid, lambda _sid: pytest.fail("no load")))
    assert chat is store.get(sid) and chat["origin"] == "started"


def test_rebuild_from_stored_turns(test_pool, session_ids, caplog):
    caplog.set_level(logging.INFO)
    sid, clock = session_ids(), FakeClock()
    with test_pool.connection() as conn:
        insert_turns(conn, sid, EMAIL, [REFUND_TURN, ("thanks", "You're welcome.")])
    store = SessionStore()
    chat = asyncio.run(store.get_or_rebuild(sid, loader_for(test_pool), now=clock))
    assert chat["origin"] == "rebuilt" and chat["email"] == EMAIL
    assert chat["used"] == clock() and chat["agent"] is None
    summary = chat["summary"].render()
    assert "E10042" in summary and "25.00" in summary and "Ticket 7" in summary
    assert "Customer asked: thanks" in summary
    assert chat["past_messages"] == ["refund order E10042", "thanks"]
    assert store.get(sid) is chat
    assert f"component=session_store event=rebuilt session={sid[:8]} turns=2" in store_logs(caplog)


def test_rebuild_of_250_turns_stays_within_the_cap(test_pool, session_ids):
    sid = session_ids()
    turns = [REFUND_TURN] + [
        (f"question {n} " + "q" * 80, "answer " + "a" * 80) for n in range(249)
    ]
    with test_pool.connection() as conn:
        insert_turns(conn, sid, EMAIL, turns)
    started = time.perf_counter()
    chat = asyncio.run(SessionStore().get_or_rebuild(sid, loader_for(test_pool)))
    elapsed_ms = (time.perf_counter() - started) * 1000
    print(f"rebuild of 250 stored turns took {elapsed_ms:.1f} ms")  # NFR6.4 measurement
    summary = chat["summary"].render()
    assert len(summary) <= 2000
    assert "E10042" in summary and "25.00" in summary and "Ticket 7" in summary


@pytest.mark.parametrize(
    ("turns", "age", "reason"),
    [
        ([], 0, "unknown"),
        ([("hello", "hi")], 25 * 3600, "expired"),
        ([("a", "b", EMAIL), ("c", "d", "mina@example.com")], 0, "mixed_emails"),
    ],
)
def test_refused_sessions(test_pool, session_ids, caplog, turns, age, reason):
    caplog.set_level(logging.INFO)
    sid, clock = session_ids(), FakeClock()
    if turns:
        with test_pool.connection() as conn:
            stored_at = datetime.fromtimestamp(clock() - age, UTC)
            insert_turns(conn, sid, EMAIL, turns, created_at=stored_at)
    store = SessionStore()
    with pytest.raises(SessionNotFound) as refused:
        asyncio.run(store.get_or_rebuild(sid, loader_for(test_pool), now=clock))
    assert refused.value.reason == reason
    assert store.get(sid) is None
    expected = f"component=session_store event=session_not_found reason={reason} session={sid[:8]}"
    assert expected in store_logs(caplog)
    assert not [line for line in store_logs(caplog) if sid in line]  # NFR5.1


def test_turns_just_inside_24_hours_are_rebuilt(test_pool, session_ids):
    sid, clock = session_ids(), FakeClock()
    with test_pool.connection() as conn:
        stored_at = datetime.fromtimestamp(clock(), UTC) - timedelta(hours=23)
        insert_turns(conn, sid, EMAIL, [("hello", "hi")], created_at=stored_at)
    chat = asyncio.run(SessionStore().get_or_rebuild(sid, loader_for(test_pool), now=clock))
    assert chat["origin"] == "rebuilt"


def test_idle_session_in_memory_expires():
    store, clock = SessionStore(), FakeClock()
    sid = store.create(EMAIL)
    store.get(sid)["used"] = clock()
    clock.advance(DAY + 3600)
    with pytest.raises(SessionNotFound) as refused:
        asyncio.run(store.get_or_rebuild(sid, lambda _sid: [], now=clock))
    assert refused.value.reason == "expired"
    assert store.get(sid) is None


def test_concurrent_first_messages_rebuild_once_and_ids_run_in_parallel():
    store = SessionStore()
    loads, gate = [], asyncio.Event

    async def scenario():
        release_a = gate()

        async def loader(sid):
            loads.append(sid)
            if sid == "a" * 32:
                await release_a.wait()
            return [
                {
                    "turn_id": 1,
                    "customer_email": EMAIL,
                    "user_message": "hi",
                    "assistant_reply": "hello",
                    "created_at": datetime.now(UTC),
                }
            ]

        first = asyncio.create_task(store.get_or_rebuild("a" * 32, loader))
        second = asyncio.create_task(store.get_or_rebuild("a" * 32, loader))
        other = await asyncio.wait_for(store.get_or_rebuild("b" * 32, loader), timeout=2)
        assert other["origin"] == "rebuilt" and not first.done()  # b did not wait for a
        release_a.set()
        one, two = await asyncio.gather(first, second)
        assert one is two
        assert one["lock"] is two["lock"]

    asyncio.run(scenario())
    assert loads.count("a" * 32) == 1 and loads.count("b" * 32) == 1


def test_failing_loader_gives_history_unavailable_and_keeps_nothing(caplog):
    caplog.set_level(logging.INFO)
    store, sid = SessionStore(), "c" * 32

    def broken(_sid):
        raise ConnectionError("database is down")

    with pytest.raises(HistoryUnavailable):
        asyncio.run(store.get_or_rebuild(sid, broken))
    assert store.get(sid) is None
    lines = store_logs(caplog)
    expected = (
        f"component=session_store event=rebuild_failed session={sid[:8]} "
        "error=ConnectionError: database is down"
    )
    assert expected in lines
    assert not [line for line in lines if sid in line]
    # a retry rebuilds once the database is back
    chat = asyncio.run(
        store.get_or_rebuild(
            sid,
            lambda _sid: [
                {
                    "turn_id": 1,
                    "customer_email": EMAIL,
                    "user_message": "x",
                    "assistant_reply": "y",
                    "created_at": datetime.now(UTC),
                }
            ],
        )
    )
    assert chat["origin"] == "rebuilt"


# ------------------------------------------------------------------ BR4.1, BR4.2 turn saving


class FakeConn:
    def __init__(self, table=True, fail=None):
        self.table, self.fail, self.sent = table, fail, []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, query, params=None):
        if self.fail and "INSERT" in query:
            raise self.fail
        self.sent.append(query)
        return self

    def fetchone(self):
        return {"t": "chat_turns" if self.table else None}

    def commit(self):
        pass


def test_failing_turn_save_is_logged_and_returns(caplog):
    caplog.set_level(logging.INFO)
    sid = "d" * 32
    store = SessionStore()
    conn = FakeConn(fail=RuntimeError("disk full"))
    assert store.persist_turn_best_effort(lambda: conn, sid, EMAIL, "secret text", "reply") is None
    lines = store_logs(caplog)
    expected = (
        f"component=session_store event=persist_failed session={sid[:8]} "
        "error=RuntimeError: disk full"
    )
    assert expected in lines
    assert not [line for line in lines if sid in line or "secret text" in line]  # NFR5.5


def test_missing_turns_table_is_logged_once(caplog):
    caplog.set_level(logging.INFO)
    store = SessionStore()
    for _ in range(2):
        store.persist_turn_best_effort(lambda: FakeConn(table=False), "e" * 32, EMAIL, "q", "a")
    missing = [line for line in store_logs(caplog) if "event=turns_table_missing" in line]
    assert missing == ["component=session_store event=turns_table_missing"]


def test_turn_save_writes_the_row(test_pool, session_ids):
    sid = session_ids()
    SessionStore().persist_turn_best_effort(test_pool.connection, sid, EMAIL, "q1", "a1")
    turns = load_turns(test_pool.connection, sid)
    assert [(t["user_message"], t["assistant_reply"]) for t in turns] == [("q1", "a1")]
