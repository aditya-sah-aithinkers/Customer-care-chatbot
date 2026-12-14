"""Liveness and readiness probes for container/cloud orchestration."""

import asyncio
import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.dependencies import db_connect, manager
from app.schemas import ReadinessResponse

router = APIRouter(tags=["health"])
log = logging.getLogger(__name__)

DB_PROBE_TIMEOUT_S = 1.5
_last_not_ready: tuple | None = None


@router.get("/health/live")
async def liveness():
    return {"status": "ok"}


def _probe_database() -> None:
    with db_connect() as conn:
        conn.execute("SELECT 1").fetchone()


async def _database_state() -> str:
    try:
        await asyncio.wait_for(asyncio.to_thread(_probe_database), DB_PROBE_TIMEOUT_S)
        return "up"
    except Exception:  # timeout or connection error: the reason may hold the URL, never shown
        return "down"


def _log_change(database: str, missing: list[str], servers: dict) -> None:
    """Log a not-ready state once when it starts or changes, not on every probe."""
    global _last_not_ready
    state = None
    if database != "up" or missing or not servers:
        state = (database, tuple(missing), bool(servers))
    if state is not None and state != _last_not_ready:
        log.warning(
            "component=health event=not_ready database=%s missing=%s%s",
            database,
            ",".join(missing),
            "" if servers else " servers=none",
        )
    _last_not_ready = state


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={503: {"model": ReadinessResponse, "description": "Not ready"}},
)
async def readiness():
    database = await _database_state()
    servers = dict(manager.server_status)
    missing = [name for name, state in servers.items() if state != "up"]
    ready = database == "up" and bool(servers) and not missing
    _log_change(database, missing, servers)
    body = ReadinessResponse(
        status="ready" if ready else "not_ready",
        ready=ready,
        database=database,
        servers=servers,
        missing=missing,
    )
    return JSONResponse(body.model_dump(), status_code=200 if ready else 503)
