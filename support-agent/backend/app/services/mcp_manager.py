"""MCP server process lifecycle, tool execution, and optional Ollama warmup."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from contextlib import AsyncExitStack
from time import perf_counter

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.config import BACKEND_ROOT

log = logging.getLogger(__name__)


def _describe(exc: BaseException) -> str:
    """Short error text: the first real cause inside (nested) exception groups, no env values."""
    while isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        exc = exc.exceptions[0]
    message = str(exc).strip()
    return f"{type(exc).__name__}: {message}"[:300] if message else type(exc).__name__


def _load_servers() -> dict:
    path = BACKEND_ROOT / "servers.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))["servers"]
    except FileNotFoundError:
        log.error("component=mcp event=config_missing path=%s", path)
        return {}


class McpManager:
    """Starts and stops all configured MCP stdio servers inside one background task."""

    def __init__(self, agent_tools):
        self.agent_tools = agent_tools
        self.sessions: dict[str, ClientSession] = {}
        self.server_status: dict[str, str] = {}
        self.server_errors: dict[str, str] = {}
        self.task: asyncio.Task | None = None
        self.stop: asyncio.Event | None = None

    async def _start_servers(self, stack: AsyncExitStack) -> None:
        self.sessions = {}
        self.server_status = {}
        self.server_errors = {}

        for name, config in _load_servers().items():
            try:
                params = StdioServerParameters(
                    command=sys.executable,
                    args=config["args"],
                    cwd=BACKEND_ROOT,
                    env=os.environ.copy(),
                )
                read, write = await stack.enter_async_context(stdio_client(params))
                session = await stack.enter_async_context(ClientSession(read, write))
                await session.initialize()
                self.sessions[name] = session
                self.server_status[name] = "up"
            except Exception as exc:
                self.server_status[name] = "down"
                self.server_errors[name] = _describe(exc)
                log.error(
                    "component=mcp event=start_failed server=%s error=%r",
                    name,
                    self.server_errors[name],
                )
        up = [name for name, state in self.server_status.items() if state == "up"]
        down = [name for name, state in self.server_status.items() if state != "up"]
        log.info("component=mcp event=started up=%s down=%s", ",".join(up), ",".join(down))

    async def _run(self, ready: asyncio.Event) -> None:
        try:
            async with AsyncExitStack() as stack:
                await self._start_servers(stack)
                await self.agent_tools.attach(self.sessions, self.server_status)
                ready.set()
                await self.stop.wait()
        finally:
            ready.set()

    async def start(self) -> None:
        ready = asyncio.Event()
        self.stop = asyncio.Event()
        self.task = asyncio.create_task(self._run(ready))
        await ready.wait()

    async def shutdown(self) -> None:
        if self.task:
            self.stop.set()
            await self.task
            self.task = None

    async def restart(self) -> None:
        await self.shutdown()
        await self.start()


def parse_result(result) -> dict:
    text = ""
    if getattr(result, "content", None):
        first = result.content[0]
        text = getattr(first, "text", "") or str(first)
    try:
        return json.loads(text)
    except Exception:
        return {"success": False, "code": "INVALID_TOOL_RESULT", "raw": text}


async def call_mcp_tool(manager: McpManager, server: str, tool: str, arguments: dict) -> dict:
    session = manager.sessions.get(server)
    if not session:
        return {
            "success": False,
            "code": "SERVER_DOWN",
            "message": f"{server} server is unavailable",
        }
    started = perf_counter()
    try:
        result = await session.call_tool(tool, arguments)
        parsed = parse_result(result)
    except Exception as exc:
        parsed = {"success": False, "code": "MCP_CALL_ERROR", "message": str(exc)}
    elapsed = round((perf_counter() - started) * 1000, 2)
    return {"result": parsed, "elapsed_ms": elapsed}


def warm_up_ollama(get_llm_fn, agent_tools) -> None:
    """Warm up local Ollama models once at startup so the first user does not wait."""
    try:
        import httpx

        from agent.prompts import POLICY_AGENT_PROMPT

        llm = get_llm_fn()
        if llm.config.provider != "ollama":
            return
        native = llm.config.base_url.rstrip("/").removesuffix("/v1")
        httpx.post(
            f"{native}/api/generate",
            json={"model": llm.config.model, "keep_alive": "60m"},
            timeout=600,
        )
        llm.complete(
            [{"role": "system", "content": POLICY_AGENT_PROMPT}, {"role": "user", "content": "Hi"}],
            agent_tools.openai_tools(),
        )
        print("Ollama model warmed up", file=sys.stderr)
    except Exception as exc:
        print(f"Ollama warm-up skipped: {exc}", file=sys.stderr)
