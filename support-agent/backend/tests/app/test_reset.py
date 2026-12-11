"""Reset restores shop data only (u3: FR4.1, FR5.3; BR2.1-BR2.3; NFR4.1, NFR5.1, NFR5.5, NFR9.4).

Uses the admin router on its own with a stubbed script runner and a stubbed MCP manager:
no script really runs, no MCP server starts. The knowledge chunk count is read from
shop_test for real.
"""

import asyncio
import logging
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import admin
from app.config import BACKEND_ROOT
from app.services.session_store import SessionStore

ORIGINAL_RUN_COMMAND = admin.run_command  # the real runner, before any test stubs it
FAKE_PASSWORD = "s3cret-hunter2"
FIELDS = {"success", "seed", "migration", "knowledge", "servers", "chats_ended", "elapsed_ms"}


class FakeManager:
    server_status = {"knowledge": "up"}

    def __init__(self):
        self.restarts = 0

    async def restart(self):
        self.restarts += 1


@pytest.fixture
def reset_client(monkeypatch, seeded_database, operator_on):
    calls, failing = [], {}

    async def fake_run_command(*args):
        calls.append(args)
        if args[0] in failing:
            raise RuntimeError(failing[args[0]])
        return f"ran {args[0]}\n"

    manager = FakeManager()
    monkeypatch.setattr(admin, "run_command", fake_run_command)
    monkeypatch.setattr(admin, "manager", manager)
    monkeypatch.setattr(admin, "session_store", SessionStore())
    app = FastAPI()
    app.include_router(admin.router)
    client = TestClient(app, headers=operator_on)  # Reset is an operator route (u5)
    return SimpleNamespace(client=client, calls=calls, failing=failing, manager=manager)


def reset_events(caplog):
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith("component=reset")]


def test_reset_runs_seed_then_migrations_and_never_ingest(reset_client, db):
    before = db.execute("SELECT count(*) AS n FROM kb_chunks").fetchone()["n"]
    response = reset_client.client.post("/api/reset")
    assert response.status_code == 200, response.text
    assert reset_client.calls == [("db/seed.py",), ("db/apply_migrations.py",)]
    body = response.json()
    assert set(body) == FIELDS and body["success"] is True
    assert body["seed"] == "ran db/seed.py" and body["migration"] == "ran db/apply_migrations.py"
    assert body["knowledge"] == f"knowledge base unchanged: {before} chunks"
    assert db.execute("SELECT count(*) AS n FROM kb_chunks").fetchone()["n"] == before
    assert reset_client.manager.restarts == 1


def test_unreadable_chunk_count_still_succeeds(reset_client, monkeypatch):
    def broken_count():  # only the count fails: the chat_history step still needs the database
        raise RuntimeError("database is down")

    monkeypatch.setattr(admin, "_count_chunks", broken_count)
    response = reset_client.client.post("/api/reset")
    assert response.status_code == 200, response.text
    assert response.json()["knowledge"] == (
        "knowledge base unchanged (chunk count unavailable: database is down)"
    )


@pytest.mark.parametrize(
    ("script", "step", "ran"),
    [
        ("db/seed.py", "seed", [("db/seed.py",)]),
        ("db/apply_migrations.py", "migrations", [("db/seed.py",), ("db/apply_migrations.py",)]),
    ],
)
def test_failing_step_is_named_and_never_success(reset_client, caplog, script, step, ran):
    caplog.set_level(logging.INFO)
    reset_client.failing[script] = f"{script} exited with code 1: boom"
    response = reset_client.client.post("/api/reset")
    assert response.status_code == 500
    assert response.json() == {
        "detail": f"Reset failed at step {step}: {script} exited with code 1: boom"
    }
    assert reset_client.calls == ran
    assert reset_client.manager.restarts == 0
    failed = f"component=reset event=step_failed step={step}"
    assert any(e.startswith(failed) for e in reset_events(caplog))


def test_one_log_line_per_step_and_the_knowledge_line(reset_client, caplog):
    caplog.set_level(logging.INFO)
    reset_client.client.post("/api/reset")
    found = reset_events(caplog)
    assert "component=reset event=step_ok step=seed" in found
    assert "component=reset event=step_ok step=migrations" in found
    knowledge = "component=reset event=knowledge knowledge base unchanged"
    assert any(e.startswith(knowledge) for e in found)


def test_silent_failing_script_error_has_no_password(reset_client, monkeypatch):
    """The seed step really runs (a child process that prints nothing and exits 1)."""
    monkeypatch.setenv("DATABASE_URL", f"postgresql://support:{FAKE_PASSWORD}@db:5432/shop")

    async def silent_failure(*args):
        reset_client.calls.append(args)
        return await ORIGINAL_RUN_COMMAND("-c", "import sys; sys.exit(1)")

    monkeypatch.setattr(admin, "run_command", silent_failure)
    response = reset_client.client.post("/api/reset")
    assert response.status_code == 500
    detail = response.json()["detail"]
    assert detail.startswith("Reset failed at step seed: ") and "(no output)" in detail
    assert FAKE_PASSWORD not in detail


def test_scripts_run_with_the_backend_folder_as_working_folder():
    output = asyncio.run(ORIGINAL_RUN_COMMAND("-c", "import os; print(os.getcwd())"))
    assert output.strip() == str(BACKEND_ROOT)


def test_no_route_starts_a_knowledge_sync():
    from app.main import app

    paths = set(app.openapi()["paths"])
    assert "/api/reset" in paths
    assert not [p for p in paths if "sync" in p.lower() or "ingest" in p.lower()]
