"""The tool console no longer swallows a failing listing (u4: FR5.5; BR4.1; NFR9.6)."""

import logging
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import tools


class Session:
    def __init__(self, error=None):
        self.error = error

    async def list_tools(self):
        if self.error:
            raise self.error
        tool = SimpleNamespace(name="get_order_status", description=None, inputSchema={})
        return SimpleNamespace(tools=[tool])


@pytest.fixture
def console(monkeypatch, operator_on):
    manager = SimpleNamespace(
        server_status={"orders": "up", "tickets": "up", "shipping": "down"},
        sessions={"orders": Session(), "tickets": Session(RuntimeError("pipe closed"))},
    )
    monkeypatch.setattr(tools, "manager", manager)
    app = FastAPI()
    app.include_router(tools.router)
    return TestClient(app, headers=operator_on)  # the tool console is an operator route (u5)


def test_failing_server_is_logged_and_shown_down(console, caplog):
    caplog.set_level(logging.INFO)
    body = console.get("/api/tools").json()
    assert body["tickets"] == {"status": "down", "tools": []}
    lines = [r.getMessage() for r in caplog.records]
    assert (
        "component=tool_console event=list_tools_failed server=tickets "
        "error=RuntimeError: pipe closed"
    ) in lines


def test_other_servers_are_still_listed(console):
    body = console.get("/api/tools").json()
    assert body["orders"]["status"] == "up"
    assert body["orders"]["tools"] == [
        {"name": "get_order_status", "description": "", "inputSchema": {}}
    ]


def test_server_without_session_is_listed_without_tools_and_no_log(console, caplog):
    caplog.set_level(logging.INFO)
    body = console.get("/api/tools").json()
    assert body["shipping"] == {"status": "down", "tools": []}
    assert not [r for r in caplog.records if "server=shipping" in r.getMessage()]
