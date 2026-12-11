"""Visible MCP start-up failures (FR5.2, BR1.2, BR2.1, NFR9.5-NFR9.7).

Runs McpManager against a temporary servers.json with tiny fake stdio servers, so no real
MCP server, database or LLM is needed.
"""

import asyncio
import json
import logging

import pytest

from app.services import mcp_manager
from app.services.mcp_manager import McpManager

HEALTHY = """
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("fake")


@mcp.tool()
def ping() -> str:
    return "pong"


mcp.run()
"""
CRASHING = "import sys\nsys.exit(3)\n"
SECRET = "sk-u1-test-secret-value-4242"


class RecordingTools:
    def __init__(self):
        self.attached = None

    async def attach(self, sessions, status):
        self.attached = (dict(sessions), dict(status))


@pytest.fixture
def backend_root(tmp_path, monkeypatch):
    monkeypatch.setattr(mcp_manager, "BACKEND_ROOT", tmp_path)
    return tmp_path


def write_servers(root, scripts):
    servers = {}
    for name, source in scripts.items():
        (root / f"{name}_server.py").write_text(source, encoding="utf-8")
        servers[name] = {"args": [f"{name}_server.py"]}
    (root / "servers.json").write_text(json.dumps({"servers": servers}), encoding="utf-8")


def start_and_stop(manager):
    async def scenario():
        await asyncio.wait_for(manager.start(), 60)
        status = dict(manager.server_status)
        errors = dict(manager.server_errors)
        await manager.shutdown()
        return status, errors

    return asyncio.run(scenario())


def test_missing_config_is_logged_with_path_and_no_server_is_up(backend_root, caplog):
    caplog.set_level(logging.INFO)
    manager = McpManager(RecordingTools())
    status, _errors = start_and_stop(manager)
    assert all(state != "up" for state in status.values())
    assert "component=mcp event=config_missing" in caplog.text
    assert str(backend_root / "servers.json") in caplog.text


def test_crashing_server_is_down_with_error_and_others_stay_up(backend_root, caplog, monkeypatch):
    caplog.set_level(logging.INFO)
    monkeypatch.setenv("FAKE_API_KEY", SECRET)
    write_servers(backend_root, {"good": HEALTHY, "broken": CRASHING})
    tools = RecordingTools()
    status, errors = start_and_stop(McpManager(tools))

    assert status == {"good": "up", "broken": "down"}
    assert errors["broken"]
    assert "good" not in errors
    assert tools.attached[1] == {"good": "up", "broken": "down"}

    failed = [r.getMessage() for r in caplog.records if "event=start_failed" in r.getMessage()]
    assert len(failed) == 1
    assert "component=mcp" in failed[0] and "server=broken" in failed[0]


def test_started_log_lists_up_and_down_servers(backend_root, caplog):
    caplog.set_level(logging.INFO)
    write_servers(backend_root, {"good": HEALTHY, "broken": CRASHING})
    start_and_stop(McpManager(RecordingTools()))
    started = [r.getMessage() for r in caplog.records if "event=started" in r.getMessage()]
    assert started == ["component=mcp event=started up=good down=broken"]


def test_app_info_lines_reach_stderr_once_without_third_party_noise():
    from app.config import configure_logging

    app_logger = logging.getLogger("app")
    before = list(app_logger.handlers)
    level = app_logger.level
    try:
        configure_logging()  # app.main may already have called it: still exactly one handler
        configure_logging()
        ours = [h for h in app_logger.handlers if getattr(h, "support_agent", False)]
        assert len(ours) == 1
        assert isinstance(ours[0], logging.StreamHandler)
        assert logging.getLogger("app.services.mcp_manager").isEnabledFor(logging.INFO)
        assert not logging.getLogger("httpx").isEnabledFor(logging.INFO)
    finally:
        for handler in [h for h in app_logger.handlers if h not in before]:
            app_logger.removeHandler(handler)
        app_logger.setLevel(level)


def test_environment_secret_never_reaches_log_or_status(backend_root, caplog, monkeypatch):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setenv("FAKE_API_KEY", SECRET)
    write_servers(backend_root, {"broken": CRASHING})
    _status, errors = start_and_stop(McpManager(RecordingTools()))
    assert SECRET not in caplog.text
    assert SECRET not in json.dumps(errors)
