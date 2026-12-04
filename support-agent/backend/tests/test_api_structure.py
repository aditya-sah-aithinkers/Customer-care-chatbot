"""Lightweight FastAPI structure tests (no database, network, or MCP startup required)."""
from app.main import app


def test_routes_and_openapi_schema_registered():
    assert app.title == "Morrow Customer Care API"

    paths = set(app.openapi()["paths"].keys())
    for expected in (
        "/health/live",
        "/health/ready",
        "/api/llm",
        "/api/customers",
        "/api/chat/start",
        "/api/chat/stream",
        "/api/db",
        "/api/db/{name}",
        "/api/tools",
        "/api/call",
        "/api/reset",
    ):
        assert expected in paths, expected
