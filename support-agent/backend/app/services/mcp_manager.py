"""MCP server process lifecycle, tool execution, and optional Ollama warmup."""
from __future__ import annotations

import asyncio
import json
import sys
from contextlib import AsyncExitStack
from time import perf_counter

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.config import BACKEND_ROOT


class McpManager:
    """Starts and stops all configured MCP stdio servers inside one background task."""

    def __init__(self, agent_tools):
        self.agent_tools = agent_tools
        self.sessions: dict[str, ClientSession] = {}
        self.server_status: dict[str, str] = {}
        self.task: asyncio.Task | None = None
        self.stop: asyncio.Event | None = None

    async def _start_servers(self, stack: AsyncExitStack) -> None:
        servers_config = json.loads((BACKEND_ROOT / "servers.json").read_text(encoding="utf-8"))
        self.sessions = {}
        self.server_status = {}

        for name, config in servers_config["servers"].items():
            try:
                import os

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
                print(f"MCP server {name} failed to start: {exc}", file=sys.stderr)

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
        return {"success": False, "code": "SERVER_DOWN", "message": f"{server} server is unavailable"}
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
