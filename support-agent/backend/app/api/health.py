"""Liveness and readiness probes for container/cloud orchestration."""
from fastapi import APIRouter, HTTPException

from app.dependencies import db_connect, manager

router = APIRouter(tags=["health"])


@router.get("/health/live")
async def liveness():
    return {"status": "ok"}


@router.get("/health/ready")
async def readiness():
    try:
        with db_connect() as conn:
            conn.execute("SELECT 1").fetchone()
    except Exception as exc:
        raise HTTPException(503, f"Database unavailable: {exc}") from exc

    down = [name for name, status in manager.server_status.items() if status != "up"]
    return {
        "status": "ready" if not down else "degraded",
        "database": "up",
        "servers": manager.server_status,
    }
