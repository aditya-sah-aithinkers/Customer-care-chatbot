"""Demo reset endpoint: reseed the shop, reapply migrations and delete the stored chat history;
the knowledge base is kept.

Reset never runs ingest: only `python -m rag.ingest [--sync]` (`scripts/task.sh kb-sync`) changes
kb_chunks. The concurrency race and gateway demos are in `admin_demos.py`, the scenario
runner in `scenarios.py`.
"""

import asyncio
import logging
import subprocess
import sys
import time

from fastapi import APIRouter, Depends, HTTPException

from app.config import BACKEND_ROOT
from app.dependencies import db_connect, manager, reset_lock, session_store
from app.operator_auth import require_operator

# Operator only (u5, FR8.1): 404 with operator mode off, 401 without the token.
router = APIRouter(prefix="/api", tags=["admin"], dependencies=[Depends(require_operator)])
log = logging.getLogger(__name__)


async def run_command(*args: str) -> str:
    """Run a backend script in a worker thread so Windows SelectorEventLoop works safely."""
    try:
        process = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, *args],
            cwd=BACKEND_ROOT,
            capture_output=True,
        )
    except OSError as err:
        raise RuntimeError(f"could not start {' '.join(args)}: {err}") from err
    if process.returncode != 0:
        output = (process.stderr or process.stdout).decode("utf-8", "replace").strip()
        raise RuntimeError(
            f"{' '.join(args)} exited with code {process.returncode}: {output or '(no output)'}"
        )
    return (process.stdout or b"").decode("utf-8", "replace")


def clear_chat_history(db_connect_fn) -> int:
    """Delete every stored chat turn (the person's decision, 2026-12-07); no table, no-op."""
    with db_connect_fn() as conn:
        if not conn.execute("SELECT to_regclass('chat_turns') AS t").fetchone()["t"]:
            return 0
        deleted = conn.execute("DELETE FROM chat_turns").rowcount
        conn.commit()
        return deleted


async def run_step(name: str, module: str) -> str:
    """One named Reset step running a backend module (`python -m <module>`)."""
    return await named_step(name, run_command("-m", module))


async def named_step(name: str, work):
    """Await one Reset step; a failure names the step in the error and the log (BR2.3)."""
    try:
        output = await work
    except Exception as err:
        message = str(err).strip() or type(err).__name__
        log.error("component=reset event=step_failed step=%s error=%r", name, message[-500:])
        raise HTTPException(500, f"Reset failed at step {name}: {message[-1500:]}") from err
    log.info("component=reset event=step_ok step=%s", name)
    return output


def _count_chunks() -> int:
    with db_connect() as conn:
        return conn.execute("SELECT count(*) AS n FROM kb_chunks").fetchone()["n"]


async def knowledge_status() -> str:
    """Reset never touches kb_chunks; say so with the current chunk count (BR2.1, BR2.2)."""
    try:
        count = await asyncio.to_thread(_count_chunks)
    except Exception as err:
        status = f"knowledge base unchanged (chunk count unavailable: {err})"
    else:
        status = f"knowledge base unchanged: {count} chunks"
    log.info("component=reset event=knowledge %s", status)
    return status


@router.post("/reset")
async def reset():
    if reset_lock.locked():
        raise HTTPException(409, "A reset is already running.")
    async with reset_lock:
        if session_store.any_busy():
            raise HTTPException(
                409,
                "The assistant is still writing a reply. Try again when it has finished.",
            )
        started = time.perf_counter()
        seed_output = await run_step("seed", "db.seed")
        migration_output = await run_step("migrations", "db.apply_migrations")
        await named_step("chat_history", asyncio.to_thread(clear_chat_history, db_connect))
        knowledge = await knowledge_status()
        await manager.restart()
        chats_ended = session_store.clear()
        return {
            "success": True,
            "seed": seed_output.strip(),
            "migration": migration_output.strip(),
            "knowledge": knowledge,
            "servers": manager.server_status,
            "chats_ended": chats_ended,
            "elapsed_ms": round((time.perf_counter() - started) * 1000),
        }
