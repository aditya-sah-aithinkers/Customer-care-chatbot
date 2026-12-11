"""Honest readiness (FR5.2, BR2.2, BR2.3, NFR4.1, NFR4.3, NFR9.1, NFR9.10).

Uses only the health router with a stub database and a stub MCP manager: no Postgres,
no MCP servers.
"""

import logging
import time
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import health
from app.schemas import ReadinessResponse

ALL_UP = {name: "up" for name in ("orders", "payments", "shipping", "tickets", "knowledge")}
FAKE_URL = "postgresql://support:hunter2pw@db:5432/shop"


class FakeConnection:
    def execute(self, _sql):
        return SimpleNamespace(fetchone=lambda: (1,))


@contextmanager
def healthy_db():
    yield FakeConnection()


@contextmanager
def broken_db():
    raise RuntimeError(f"connection to {FAKE_URL} refused")
    yield  # pragma: no cover


@contextmanager
def slow_db():
    time.sleep(3)
    yield FakeConnection()


@pytest.fixture
def ready_client(monkeypatch):
    def build(db=healthy_db, servers=None):
        statuses = dict(ALL_UP if servers is None else servers)
        monkeypatch.setattr(health, "db_connect", db)
        monkeypatch.setattr(health, "manager", SimpleNamespace(server_status=statuses))
        monkeypatch.setattr(health, "_last_not_ready", None, raising=False)
        app = FastAPI()
        app.include_router(health.router)
        return TestClient(app)

    return build


def test_all_up_is_200_ready(ready_client):
    response = ready_client().get("/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body == {
        "status": "ready",
        "ready": True,
        "database": "up",
        "servers": ALL_UP,
        "missing": [],
    }
    ReadinessResponse.model_validate(body)


def test_one_server_down_is_503_naming_it(ready_client):
    response = ready_client(servers={**ALL_UP, "knowledge": "down"}).get("/health/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready" and body["ready"] is False
    assert body["database"] == "up"
    assert body["missing"] == ["knowledge"]
    ReadinessResponse.model_validate(body)


def test_database_error_is_503_with_same_body_shape(ready_client):
    response = ready_client(db=broken_db).get("/health/ready")
    assert response.status_code == 503
    body = response.json()
    assert "detail" not in body
    assert body["database"] == "down" and body["ready"] is False
    assert body["servers"] == ALL_UP and body["missing"] == []
    ReadinessResponse.model_validate(body)


def test_slow_database_answers_503_within_two_seconds(ready_client):
    # One long-lived event loop, as under uvicorn: a per-request TestClient loop would wait
    # for the abandoned probe thread while closing, which is a test-harness artefact.
    with ready_client(db=slow_db) as client:
        started = time.perf_counter()
        response = client.get("/health/ready")
        elapsed = time.perf_counter() - started
    assert response.status_code == 503
    assert response.json()["database"] == "down"
    assert elapsed < 2.0


def test_manager_never_started_is_503_with_empty_servers(ready_client):
    response = ready_client(servers={}).get("/health/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["servers"] == {} and body["ready"] is False
    ReadinessResponse.model_validate(body)


def test_body_never_contains_connection_string(ready_client):
    text = ready_client(db=broken_db).get("/health/ready").text
    assert "postgresql://" not in text
    assert "hunter2pw" not in text
    assert "DATABASE_URL" not in text


def test_not_ready_is_logged_on_change_only(ready_client, caplog):
    caplog.set_level(logging.INFO)
    client = ready_client(servers={**ALL_UP, "orders": "down"})
    client.get("/health/ready")
    client.get("/health/ready")
    lines = [r.getMessage() for r in caplog.records if "event=not_ready" in r.getMessage()]
    assert lines == ["component=health event=not_ready database=up missing=orders"]
    assert all("hunter2pw" not in r.getMessage() for r in caplog.records)
