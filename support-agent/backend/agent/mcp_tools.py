"""Connects to every MCP server in servers.json and gives the model a clean tool menu.

Two safety rules are enforced HERE, in code, not in the prompt:

  1. Identity comes from the session, never from the model. The model does not see a
     customer_email parameter at all, and whatever it passes is overwritten with the
     signed-in customer's email. A confused or tricked model cannot act as someone else.
  2. The model does not invent idempotency keys. They are derived from the conversation,
     the tool and the request, so the same request always gets the same key and a retry
     can never refund twice.
"""

import copy
import hashlib
import json
import os
import re
import sys
from contextlib import AsyncExitStack
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]

HIDDEN_FROM_MODEL = ("customer_email", "idempotency_key")
# Tools the model does not get. The chat customer is already signed in, and every order tool checks
# that the order belongs to them, so verify_customer only cost the model a slow extra step.
TOOLS_NOT_FOR_MODEL = {"verify_customer"}
# Free text must not change the key: the same refund with a reworded reason is still the
# same refund.
KEY_IGNORES = {"reason", "details", "summary", "note", "body", "subject"}


def clean_schema(node):
    """Make a tool's JSON schema simple enough for every provider (no titles, no 'anyOf null')."""
    if isinstance(node, list):
        return [clean_schema(item) for item in node]
    if not isinstance(node, dict):
        return node
    node = dict(node)
    options = node.pop("anyOf", None)
    if options is not None:
        real = [o for o in options if o.get("type") != "null"]
        if len(real) == 1:
            node = {**clean_schema(real[0]), **{k: v for k, v in node.items() if k != "type"}}
        else:
            node["anyOf"] = [clean_schema(o) for o in real]
    node.pop("title", None)
    if node.get("default", 0) is None:
        node.pop("default")
    return {key: clean_schema(value) for key, value in node.items()}


def to_openai_tool(tool):
    schema = clean_schema(copy.deepcopy(tool.inputSchema or {"type": "object", "properties": {}}))
    props = schema.setdefault("properties", {})
    for hidden in HIDDEN_FROM_MODEL:
        props.pop(hidden, None)
    required = [name for name in schema.get("required", []) if name in props]
    if required:
        schema["required"] = required
    else:
        schema.pop("required", None)
    schema.setdefault("type", "object")
    # Drop sentences about parameters the model no longer controls, e.g. "Reuse the SAME
    # idempotency_key when retrying": we handle that, and mentioning it would confuse the model.
    sentences = re.split(r"(?<=[.!?])\s+", " ".join((tool.description or "").split()))
    description = " ".join(s for s in sentences if not any(h in s for h in HIDDEN_FROM_MODEL))
    return {
        "type": "function",
        "function": {"name": tool.name, "description": description, "parameters": schema},
    }


class McpTools:
    """Use as:  async with McpTools() as tools: ..."""

    def __init__(self, servers_file=None):
        self.servers_file = Path(servers_file or ROOT / "servers.json")
        self.tools = {}  # tool name -> MCP tool description
        self.routes = {}  # tool name -> session of the server that owns it
        self.server_of = {}  # tool name -> server name (for display)
        self.status = {}  # server name -> "up" / "down"
        self.errors = {}

    async def _register(self, name, session):
        for tool in (await session.list_tools()).tools:
            self.tools[tool.name] = tool
            self.routes[tool.name] = session
            self.server_of[tool.name] = name

    async def attach(self, sessions, status=None):
        """Use MCP sessions someone else already started (the web app does this)."""
        self.tools, self.routes, self.server_of = {}, {}, {}
        self.status, self.errors = dict(status or {}), {}
        for name, session in sessions.items():
            try:
                await self._register(name, session)
                self.status[name] = "up"
            except Exception as exc:
                self.status[name] = "down"
                self.errors[name] = str(exc)
        return self

    async def __aenter__(self):
        self._stack = AsyncExitStack()
        await self._stack.__aenter__()
        servers = json.loads(self.servers_file.read_text())["servers"]
        for name, spec in servers.items():
            try:
                params = StdioServerParameters(
                    command=sys.executable, args=spec["args"], cwd=ROOT, env=os.environ.copy()
                )
                read, write = await self._stack.enter_async_context(stdio_client(params))
                session = await self._stack.enter_async_context(ClientSession(read, write))
                await session.initialize()
                await self._register(name, session)
                self.status[name] = "up"
            except Exception as exc:  # one broken server must not take the others down
                self.status[name] = "down"
                self.errors[name] = str(exc)
        return self

    async def __aexit__(self, *exc_info):
        await self._stack.aclose()

    def openai_tools(self):
        return [
            to_openai_tool(tool)
            for name, tool in self.tools.items()
            if name not in TOOLS_NOT_FOR_MODEL
        ]

    def prepare_args(self, name, args, session_id, customer_email):
        """What actually gets sent: unknown params dropped, identity and key filled in by us."""
        tool = self.tools.get(name)
        if tool is None:
            return dict(args)
        props = (tool.inputSchema or {}).get("properties", {})
        clean = {k: v for k, v in args.items() if k in props and k not in HIDDEN_FROM_MODEL}
        if "customer_email" in props:
            clean["customer_email"] = customer_email
        if "idempotency_key" in props:
            basis = {
                k: v for k, v in clean.items() if k not in KEY_IGNORES and k != "customer_email"
            }
            digest = hashlib.sha256(
                f"{session_id}|{name}|{json.dumps(basis, sort_keys=True, default=str)}".encode()
            ).hexdigest()[:24]
            clean["idempotency_key"] = f"agt-{digest}"
        return clean

    async def call(self, name, arguments):
        session = self.routes.get(name)
        if session is None:
            return {
                "success": False,
                "code": "UNKNOWN_TOOL",
                "message": f"There is no tool called '{name}'.",
            }
        try:
            result = await session.call_tool(name, arguments)
            text = result.content[0].text if result.content else ""
            if result.isError:
                return {"success": False, "code": "TOOL_ERROR", "message": text[:300]}
            return json.loads(text)
        except json.JSONDecodeError:
            return {"success": False, "code": "INVALID_TOOL_RESULT", "message": text[:300]}
        except Exception as exc:
            return {"success": False, "code": "TOOL_CALL_FAILED", "message": str(exc)[:300]}
