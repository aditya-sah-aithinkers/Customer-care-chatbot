"""Policy answers survive file removal and Reset; kb-sync adds and removes (u3: FR4.1, FR4.2).

The whole chat pipeline runs as in test_orchestrator.py: a scripted stand-in plays the model
(triage, policy agent, checker), the five MCP servers are real and retrieval reads kb_chunks
in shop_test. Policy files are never deleted from the repository: they are moved to a temp
folder and moved back in `finally`. `restore_kb` re-syncs the real folder afterwards.
"""

import asyncio
import shutil
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from kb_helpers import REAL_KNOWLEDGE_DIR, chunk_rows, write_policy
from scripted import APPROVE, STRICT, make_llm, msg_text, msg_tools, triage_json

from agent.mcp_tools import McpTools
from agent.orchestrator import SupportOrchestrator
from app.api import admin
from app.services.session_store import SessionStore
from rag import ingest

pytestmark = pytest.mark.usefixtures("restore_kb")
RETURN_QUESTION = "How long do I have to return something?"
RETURN_REPLY = "You can return most items within 30 days of delivery."
MOON_QUESTION = "How long does delivery to the Moon base take?"
MOON_FILE = "moon_delivery.md"


async def ask(tools, question, reply):
    """One customer turn: triage -> policy agent (search_policy, reply) -> checker approves."""
    llm = make_llm(
        [
            triage_json("policy_question"),
            msg_tools(("search_policy", {"query": question})),
            msg_text(reply),
            APPROVE,
        ]
    )
    bot = SupportOrchestrator(tools, llm, "ravi@example.com", **STRICT)
    return await bot.handle(question)


def found_sources(turn):
    search = next(s for s in turn.trace if s["tool"] == "search_policy")
    assert search["result"]["success"], search["result"]
    return [r["source"] for r in search["result"]["results"]], search["result"]


def assert_grounded(turn, source, needle):
    assert turn.stopped == "final", (turn.stopped, turn.error)
    assert turn.verdicts and all(v["approved"] for v in turn.verdicts)
    sources, result = found_sources(turn)
    assert result["confident"] and sources[0] == source
    assert needle in result["results"][0]["text"]


@pytest.fixture
def reset_client(monkeypatch, operator_on):
    """Reset with the seed and migration scripts stubbed; the chunk count is real."""

    async def fake_run_command(*args):
        return f"ran {args[0]}"

    class Manager:
        server_status = {"knowledge": "up"}

        async def restart(self):
            return None

    monkeypatch.setattr(admin, "run_command", fake_run_command)
    monkeypatch.setattr(admin, "manager", Manager())
    monkeypatch.setattr(admin, "session_store", SessionStore())
    app = FastAPI()
    app.include_router(admin.router)
    return TestClient(app, headers=operator_on)  # Reset is an operator route (u5)


def test_answers_survive_removed_files_and_reset(db, tmp_path, reset_client):
    stash = tmp_path / "stash"
    stash.mkdir()
    moved = [shutil.move(str(p), stash / p.name) for p in REAL_KNOWLEDGE_DIR.glob("*.md")]
    try:
        assert moved and list(REAL_KNOWLEDGE_DIR.glob("*.md")) == []
        report = ingest.run()  # plain ingest with every file gone removes nothing (BR1.1)
        assert report["removed"] == 0 and "returns_and_refunds.md" in report["orphaned"]
        before = len(chunk_rows(db))

        async def scenario():
            async with McpTools() as tools:
                first = await ask(tools, RETURN_QUESTION, RETURN_REPLY)
                response = reset_client.post("/api/reset")
                second = await ask(tools, RETURN_QUESTION, RETURN_REPLY)
                return first, response, second

        first, response, second = asyncio.run(scenario())
        assert_grounded(first, "returns_and_refunds.md", "30 days")
        assert response.status_code == 200, response.text
        assert response.json()["knowledge"] == f"knowledge base unchanged: {before} chunks"
        assert len(chunk_rows(db)) == before
        assert_grounded(second, "returns_and_refunds.md", "30 days")
    finally:
        for path in stash.glob("*.md"):
            shutil.move(str(path), REAL_KNOWLEDGE_DIR / path.name)
    assert len(list(REAL_KNOWLEDGE_DIR.glob("*.md"))) == len(moved)


def _knowledge_copy(tmp_path) -> Path:
    work = tmp_path / "knowledge"
    shutil.copytree(REAL_KNOWLEDGE_DIR, work)
    write_policy(
        work,
        MOON_FILE,
        "Moon delivery",
        "Moon base delivery takes nine weeks by lunar freighter.",
    )
    return work


def test_kb_sync_adds_a_new_policy_then_removes_it(db, tmp_path):
    work = _knowledge_copy(tmp_path)
    added = ingest.run(work, sync=True)
    assert added["added"] == 1 and added["removed"] == 0

    async def with_moon_file():
        async with McpTools() as tools:
            return await ask(tools, MOON_QUESTION, "Moon base delivery takes nine weeks.")

    turn = asyncio.run(with_moon_file())
    assert_grounded(turn, MOON_FILE, "nine weeks")

    (work / MOON_FILE).unlink()
    removed = ingest.run(work, sync=True)
    assert removed["removed"] == 1 and removed["orphaned"] == [MOON_FILE]
    assert chunk_rows(db, MOON_FILE) == []

    async def without_moon_file():
        async with McpTools() as tools:
            return await ask(tools, MOON_QUESTION, "I am not sure about Moon deliveries.")

    sources, _ = found_sources(asyncio.run(without_moon_file()))
    assert MOON_FILE not in sources
