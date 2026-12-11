"""Customer chat, SSE streaming, demo customers, and LLM status endpoints."""

import asyncio
import json
import logging
import time

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from agent.llm import LLMError
from agent.orchestrator import SupportOrchestrator
from app.config import AGENT_CHECKER, AGENT_TRIAGE, DEMO_CUSTOMERS
from app.dependencies import (
    RESETTING,
    agent_tools,
    db_connect,
    get_llm,
    manager,
    reset_lock,
    session_store,
)
from app.schemas import (
    HISTORY_UNAVAILABLE_MESSAGE,
    ChatMessage,
    ChatStart,
    SessionNotFoundDetail,
)
from app.services.chat_turns import load_turns
from app.services.session_store import HistoryUnavailable, SessionNotFound

router = APIRouter(prefix="/api", tags=["chat"])
log = logging.getLogger(__name__)


@router.get("/llm")
async def llm_info():
    try:
        cfg = get_llm().config
        return {
            "ok": True,
            "provider": cfg.provider,
            "model": cfg.model,
            "fallbacks": cfg.fallback_models,
            "servers": manager.server_status,
            "agents": {"triage": AGENT_TRIAGE, "checker": AGENT_CHECKER},
        }
    except LLMError as err:
        return {"ok": False, "error": str(err), "servers": manager.server_status}


@router.get("/customers")
async def customers():
    with db_connect() as conn:
        rows = conn.execute(
            """SELECT c.email, c.name, o.order_id, o.status, o.total, o.placed_at
               FROM customers c LEFT JOIN orders o USING (customer_id)
               WHERE c.email = ANY(%s) ORDER BY c.email, o.placed_at DESC""",
            (DEMO_CUSTOMERS,),
        ).fetchall()
    people = {}
    for row in rows:
        person = people.setdefault(
            row["email"],
            {"email": row["email"], "name": row["name"], "orders": []},
        )
        if row["order_id"] and len(person["orders"]) < 6:
            person["orders"].append(
                {"order_id": row["order_id"], "status": row["status"], "total": str(row["total"])}
            )
    return [people[e] for e in DEMO_CUSTOMERS if e in people]


@router.post("/chat/start")
async def chat_start(request: ChatStart):
    email = request.email.strip().lower()
    if email not in DEMO_CUSTOMERS:
        raise HTTPException(400, "Unknown demo customer")
    if reset_lock.locked():
        raise HTTPException(503, RESETTING)
    session_id = session_store.create(email)
    return {"session_id": session_id, "email": email}


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, default=str)}\n\n"


@router.post("/chat/stream")
async def chat_stream(request: ChatMessage):
    if reset_lock.locked():
        raise HTTPException(503, RESETTING)
    text = request.message.strip()[:2000]
    if not text:
        raise HTTPException(400, "Empty message")
    try:  # a session left memory in a restart is restored from its stored turns (FR6.3)
        chat = await session_store.get_or_rebuild(
            request.session_id,
            lambda sid: asyncio.to_thread(load_turns, db_connect, sid),
        )
    except SessionNotFound:
        raise HTTPException(404, SessionNotFoundDetail().model_dump()) from None
    except HistoryUnavailable:
        raise HTTPException(503, HISTORY_UNAVAILABLE_MESSAGE) from None

    queue: asyncio.Queue = asyncio.Queue()

    async def work():
        try:
            async with chat["lock"]:
                if reset_lock.locked():
                    await queue.put({"type": "error", "message": RESETTING})
                    return
                chat["used"] = time.time()
                try:
                    llm = get_llm()
                except LLMError as err:
                    await queue.put({"type": "error", "message": str(err)})
                    return
                if chat["agent"] is None:
                    chat["agent"] = SupportOrchestrator(
                        agent_tools,
                        llm,
                        chat["email"],
                        checker=AGENT_CHECKER,
                        triage=AGENT_TRIAGE,
                        session_id=request.session_id,
                        summary=chat["summary"] or "",
                        past_messages=chat["past_messages"],
                    )
                started = time.perf_counter()
                turn = await chat["agent"].handle(text, on_event=queue.put)
                await asyncio.to_thread(
                    session_store.persist_turn_best_effort,
                    db_connect,
                    request.session_id,
                    chat["email"],
                    text,
                    turn.reply,
                )
                await queue.put(
                    {
                        "type": "reply",
                        "text": turn.reply,
                        "stopped": turn.stopped,
                        "steps": turn.llm_calls,
                        "error": turn.error,
                        "revised": turn.revised,
                        "model": getattr(llm, "last_model", llm.config.model),
                        "elapsed_ms": round((time.perf_counter() - started) * 1000),
                    }
                )
        except Exception as exc:
            log.warning(
                "component=chat event=turn_failed session=%s error=%s: %s",
                request.session_id[:8],
                type(exc).__name__,
                exc,
            )
            await queue.put({"type": "error", "message": f"Agent failed: {exc}"})
        finally:
            await queue.put(None)

    task = asyncio.create_task(work())

    async def events():
        yield _sse({"type": "start"})
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=15)
            except TimeoutError:
                yield ": keep-alive\n\n"
                continue
            if event is None:
                break
            yield _sse(event)
        await task

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
