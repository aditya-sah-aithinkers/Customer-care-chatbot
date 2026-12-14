"""Operator token check, guard and mode-off 404 (u5: FR8.1; BR2.1-BR2.3, BR3.1;
NFR5.3-NFR5.5, NFR5.10-NFR5.12, NFR5.15, NFR5.16, NFR9.14).

First the building blocks on a small app, then every real operator route on app.main.
Settings come from the operator_on / operator_off fixtures; no test reads the real .env.
"""

import importlib.util
import logging
from types import SimpleNamespace

import pytest
from conftest import OPERATOR_TEST_TOKEN
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app import config
from app import main as main_module
from app import operator_auth as operator
from app.api import admin, admin_demos, chat, db_viewer, scenarios, tools
from app.operator_auth import (
    OPERATOR_PATHS,
    OperatorModeMiddleware,
    OperatorSettings,
    check_credential,
    is_operator_path,
    require_operator,
)
from app.schemas import OPERATOR_TOKEN_REQUIRED
from app.services.session_store import SessionStore

ON = OperatorSettings(mode="on", token=OPERATOR_TEST_TOKEN)
main_app = main_module.app


def operator_lines(caplog):
    return [
        r.getMessage() for r in caplog.records if r.getMessage().startswith("component=operator")
    ]


@pytest.mark.parametrize("header", [None, "", "Basic abc", "Bearer", "Bearer   ", "Token x"])
def test_a_missing_or_non_bearer_header_is_missing(header):
    assert check_credential(header, ON) == "missing"


@pytest.mark.parametrize(
    "sent",
    [
        "x" * 40,  # same length, wrong
        OPERATOR_TEST_TOKEN[:-1],  # different length
        OPERATOR_TEST_TOKEN + "x",
        "tökén-ünïcødé-0123456789abcdefghijklmn",  # non-ASCII: no exception
        "\udcff" * 40,  # cannot be encoded as UTF-8: invalid, no exception
    ],
)
def test_a_wrong_token_is_invalid_without_an_exception(sent):
    assert check_credential(f"Bearer {sent}", ON) == "invalid"


def test_the_right_token_is_valid_and_the_scheme_is_case_insensitive():
    assert check_credential(f"Bearer {OPERATOR_TEST_TOKEN}", ON) == "valid"
    assert check_credential(f"bearer {OPERATOR_TEST_TOKEN}", ON) == "valid"


def test_mode_off_never_accepts_a_token():
    off = OperatorSettings(mode="off", token=OPERATOR_TEST_TOKEN)
    assert check_credential(f"Bearer {OPERATOR_TEST_TOKEN}", off) == "invalid"


def test_the_compare_is_constant_time(monkeypatch):
    calls = []
    real = operator.hmac.compare_digest

    def spy(a, b):
        calls.append((type(a), type(b)))
        return real(a, b)

    monkeypatch.setattr(operator.hmac, "compare_digest", spy)
    assert check_credential(f"Bearer {OPERATOR_TEST_TOKEN}", ON) == "valid"
    assert check_credential("Bearer short", ON) == "invalid"  # no early return on length
    assert calls == [(bytes, bytes), (bytes, bytes)]


def test_there_are_fourteen_operator_paths():
    assert len(OPERATOR_PATHS) == len(set(OPERATOR_PATHS)) == 14
    assert "/api/db/{name}" in OPERATOR_PATHS


@pytest.mark.parametrize(
    "path, expected",
    [
        ("/api/reset", True),
        ("/api/reset/", True),
        ("/api//reset", True),
        ("/api/db", True),
        ("/api/db/orders", True),
        ("/api/gateway-demo", True),
        ("/api/scenarios/run", True),
        ("/api/chat/stream", False),
        ("/api/operator/status", False),
        ("/api/customers", False),
        ("/health/ready", False),
        ("/api/dbx", False),
    ],
)
def test_operator_path_matching(path, expected):
    assert is_operator_path(path) is expected


@pytest.fixture
def small_app():
    app = FastAPI()
    app.add_middleware(OperatorModeMiddleware)
    ran = []

    @app.post("/api/reset", dependencies=[Depends(require_operator)])
    async def reset():
        ran.append("reset")
        return {"success": True}

    @app.get("/api/customers")
    async def customers():
        return ["public"]

    return TestClient(app), ran


def test_mode_off_answers_404_before_routing(small_app, operator_off):
    client, ran = small_app
    for method, path in [("POST", "/api/reset"), ("GET", "/api/reset"), ("POST", "/api/reset/")]:
        response = client.request(method, path, headers={"Authorization": "Bearer whatever"})
        assert response.status_code == 404 and response.json() == {"detail": "Not Found"}
    assert ran == []
    assert client.get("/api/customers").json() == ["public"]


def test_mode_on_without_a_valid_token_answers_401(small_app, operator_on, caplog):
    caplog.set_level(logging.INFO, logger="app.operator_auth")
    client, ran = small_app
    for headers, reason in [
        ({}, "missing"),
        ({"Authorization": "Basic abc"}, "missing"),
        ({"Authorization": "Bearer wrong-token"}, "invalid"),
    ]:
        response = client.post("/api/reset", headers=headers)
        assert response.status_code == 401
        assert response.json() == {"detail": OPERATOR_TOKEN_REQUIRED}
        assert response.headers["www-authenticate"] == "Bearer"
        assert operator_lines(caplog)[-1] == (
            f"component=operator event=auth_failed path=/api/reset reason={reason}"
        )
    assert ran == []
    assert OPERATOR_TEST_TOKEN not in caplog.text


def test_mode_on_with_the_token_runs_and_logs_the_action(small_app, operator_on, caplog):
    caplog.set_level(logging.INFO, logger="app.operator_auth")
    client, ran = small_app
    response = client.post("/api/reset", headers=operator_on)
    assert response.status_code == 200 and response.json() == {"success": True}
    assert ran == ["reset"]
    assert operator_lines(caplog) == ["component=operator event=action path=/api/reset"]
    assert OPERATOR_TEST_TOKEN not in caplog.text


# ---- the real routes on app.main --------------------------------------------------------

ROUTES = [  # the 15 method-route handlers behind the 14 operator paths
    ("POST", "/api/reset"),
    ("POST", "/api/call"),
    ("GET", "/api/gateway"),
    ("POST", "/api/gateway"),
    ("POST", "/api/gateway-demo"),
    ("POST", "/api/race"),
    ("POST", "/api/scenarios/run"),
    ("GET", "/api/db"),
    ("GET", "/api/db/orders"),
    ("GET", "/api/tools"),
    ("GET", "/api/audit"),
    ("GET", "/api/refunds"),
    ("GET", "/api/escalations"),
    ("GET", "/api/outbox"),
    ("GET", "/api/lost-reports"),
]
WRONG_METHODS = [("GET", "/api/reset"), ("DELETE", "/api/call"), ("PUT", "/api/db/orders")]
BODIES = {"/api/call": {"server": "orders", "tool": "x", "arguments": {}}, "/api/gateway": {}}


@pytest.fixture
def tripwires(monkeypatch):
    """Endpoint work that must never run on a refused request (NFR5.11)."""
    ran = []

    def trip(name):
        def fail(*_args, **_kwargs):
            ran.append(name)
            raise AssertionError(f"{name} ran on a refused request")

        return fail

    monkeypatch.setattr(admin, "run_command", trip("run_command"))
    for module in (admin, admin_demos, tools, db_viewer):
        monkeypatch.setattr(module, "db_connect", trip("db_connect"))
    for module in (admin_demos, tools, scenarios):
        monkeypatch.setattr(module, "call_mcp_tool", trip("call_mcp_tool"))
    return ran


def send(client, method, path, headers=None):
    body = {"mode": "ok"} if path == "/api/gateway" and method == "POST" else BODIES.get(path)
    return client.request(method, path, headers=headers or {}, json=body)


@pytest.mark.parametrize("method, path", ROUTES + WRONG_METHODS)
def test_mode_off_every_operator_route_is_404(method, path, operator_off, tripwires):
    client = TestClient(main_app)
    for headers in ({}, {"Authorization": f"Bearer {OPERATOR_TEST_TOKEN}"}):
        response = send(client, method, path, headers)
        assert response.status_code == 404, response.text
        assert response.json() == {"detail": "Not Found"}
    assert tripwires == []


@pytest.mark.parametrize("method, path", ROUTES)
def test_mode_on_every_operator_route_refuses_a_bad_token(
    method, path, operator_on, tripwires, caplog
):
    caplog.set_level(logging.INFO, logger="app.operator_auth")
    client = TestClient(main_app)
    for headers, reason in [
        ({}, "missing"),
        ({"Authorization": f"Basic {OPERATOR_TEST_TOKEN}"}, "missing"),
        ({"Authorization": f"Bearer {OPERATOR_TEST_TOKEN[:-1]}x"}, "invalid"),
    ]:
        response = send(client, method, path, headers)
        assert response.status_code == 401, response.text
        assert response.json() == {"detail": OPERATOR_TOKEN_REQUIRED}
        assert response.headers["www-authenticate"] == "Bearer"
        expected = f"component=operator event=auth_failed path={path} reason={reason}"
        assert operator_lines(caplog)[-1] == expected
    assert tripwires == []
    assert OPERATOR_TEST_TOKEN[:-1] not in caplog.text


@pytest.fixture
def stubbed_admin(monkeypatch, seeded_database):
    """Reset and the tool console with their scripts, MCP calls and manager stubbed."""

    async def fake_run_command(*args):
        return f"ran {args[0]}"

    async def fake_call(_manager, server, tool, arguments):
        return {"result": {"success": True, "server": server, "tool": tool}, "elapsed_ms": 1}

    manager = SimpleNamespace(server_status={"orders": "up"}, sessions={})

    async def restart():
        return None

    manager.restart = restart
    monkeypatch.setattr(admin, "run_command", fake_run_command)
    monkeypatch.setattr(admin, "clear_chat_history", lambda _connect: 0)
    monkeypatch.setattr(admin, "manager", manager)
    monkeypatch.setattr(admin, "session_store", SessionStore())
    monkeypatch.setattr(tools, "manager", manager)
    monkeypatch.setattr(tools, "call_mcp_tool", fake_call)


def test_mode_on_with_the_token_the_routes_work_as_today(operator_on, stubbed_admin, caplog):
    caplog.set_level(logging.INFO, logger="app.operator_auth")
    client = TestClient(main_app, headers=operator_on)
    reset = client.post("/api/reset")
    assert reset.status_code == 200 and reset.json()["success"] is True
    call = client.post("/api/call", json={"server": "orders", "tool": "t", "arguments": {}})
    assert call.json()["result"] == {"success": True, "server": "orders", "tool": "t"}
    assert "tables" in client.get("/api/db").json()
    assert client.get("/api/db/orders").json()["table"] == "orders"
    modes = {"ok", "reject", "timeout_after", "timeout_before"}
    assert client.get("/api/gateway").json()["mode"] in modes
    assert client.post("/api/gateway", json={"mode": "ok"}).json() == {
        "success": True,
        "mode": "ok",
    }
    assert client.get("/api/tools").json() == {"orders": {"status": "up", "tools": []}}
    actions = [line for line in operator_lines(caplog) if "event=action" in line]
    assert actions[0] == "component=operator event=action path=/api/reset"
    assert len(actions) == 7
    assert OPERATOR_TEST_TOKEN not in caplog.text


def test_public_routes_need_no_token_with_mode_on(operator_on, seeded_database, monkeypatch):
    monkeypatch.setattr(chat, "session_store", SessionStore())
    client = TestClient(main_app)
    assert client.get("/api/customers").status_code == 200
    assert client.get("/api/llm").status_code == 200
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").status_code in {200, 503}
    started = client.post("/api/chat/start", json={"email": "ravi@example.com"})
    assert started.status_code == 200 and started.json()["session_id"]
    unknown = client.post("/api/chat/stream", json={"session_id": "nope", "message": "hi"})
    assert unknown.status_code == 404 and unknown.json()["detail"]["code"] == "SESSION_NOT_FOUND"


def _app_built_with(monkeypatch, settings):
    """Build app.main's app again with these settings, without replacing app.main itself."""
    monkeypatch.setattr(config, "OPERATOR", settings)
    spec = importlib.util.spec_from_file_location("main_docs_probe", main_module.__file__)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.app


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_api_docs_are_off_in_mode_off_and_on_in_mode_on(path, monkeypatch):
    off = TestClient(_app_built_with(monkeypatch, OperatorSettings()))
    assert off.get(path).status_code == 404
    on = TestClient(_app_built_with(monkeypatch, ON))
    assert on.get(path).status_code == 200


# ---- GET /api/operator/status (functional-spec W3, BR4.1) ------------------------------

STATUS_ROWS = [
    ("off", None, {"enabled": False}),
    ("off", f"Bearer {OPERATOR_TEST_TOKEN}", {"enabled": False, "authorized": False}),
    ("on", None, {"enabled": True}),
    ("on", f"Bearer {OPERATOR_TEST_TOKEN}", {"enabled": True, "authorized": True}),
    ("on", "Basic wrong-format", {"enabled": True, "authorized": False}),
    ("on", "Bearer wrong-token-value", {"enabled": True, "authorized": False}),
]


@pytest.mark.parametrize("mode, header, expected", STATUS_ROWS)
def test_status_route_is_public_and_never_401(mode, header, expected, monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger="app")
    monkeypatch.setattr(config, "OPERATOR", ON if mode == "on" else OperatorSettings())
    headers = {"Authorization": header} if header else {}
    response = TestClient(main_app).get("/api/operator/status", headers=headers)
    assert response.status_code == 200 and response.json() == expected
    failed = [line for line in operator_lines(caplog) if "status_check_failed" in line]
    logged = (
        [] if expected.get("authorized", True) else ["component=operator event=status_check_failed"]
    )
    assert failed == logged
    assert OPERATOR_TEST_TOKEN not in caplog.text and "wrong-token-value" not in caplog.text
