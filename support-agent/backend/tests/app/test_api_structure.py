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


def test_readiness_contract_documents_200_and_503_with_one_body():
    ready = app.openapi()["paths"]["/health/ready"]["get"]["responses"]
    assert set(ready) >= {"200", "503"}
    for code in ("200", "503"):
        schema = ready[code]["content"]["application/json"]["schema"]
        assert schema["$ref"].endswith("/ReadinessResponse"), code


def test_readiness_schema_has_no_degraded_status():
    schemas = app.openapi()["components"]["schemas"]
    status = schemas["ReadinessResponse"]["properties"]["status"]
    assert set(status["enum"]) == {"ready", "not_ready"}
    assert set(schemas["ReadinessResponse"]["required"]) == {
        "status",
        "ready",
        "database",
        "servers",
        "missing",
    }
