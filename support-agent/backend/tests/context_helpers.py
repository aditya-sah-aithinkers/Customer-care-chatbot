"""Message builders, fakes and checks shared by the u4 context and session tests."""

import json
import os
import subprocess
import sys
from pathlib import Path

from scripted import msg_text, msg_tools

SYSTEM = {"role": "system", "content": "System prompt."}
BACKEND = Path(__file__).resolve().parents[1]
MARKER_ROOM = len("[truncated: 99999 more characters]")

# structured tool results, as the MCP servers return them
RESULTS = {
    "refund_e2001": {
        "success": True,
        "refund_id": 12,
        "order_id": "E2001",
        "refunded": "10.00",
        "status": "completed",
    },
    "credit_e2002": {"success": True, "credit_id": 5, "credit": "15.00"},
    "ticket_9_open": {"success": True, "escalation_id": 9, "status": "open", "priority": "normal"},
    "refund_e2004": {
        "success": True,
        "refund_id": 14,
        "order_id": "E2004",
        "refunded": "4.50",
        "status": "pending",
    },
    "ticket_9_closed": {
        "success": True,
        "escalation_id": 9,
        "status": "closed",
        "order_id": "E2003",
    },
    "refund_denied": {"success": False, "code": "EXCEEDS_BALANCE", "message": "too much"},
    "ticket_7_open": {"success": True, "escalation_id": 7, "status": "open", "priority": "normal"},
}


def payload_chars(messages):
    """Characters in a payload, measured the way NFR6.1 counts them."""
    return sum(
        len(str(m.get("content") or ""))
        + (len(json.dumps(m["tool_calls"], default=str)) if m.get("tool_calls") else 0)
        for m in messages
    )


def call(call_id, name, **args):
    function = {"name": name, "arguments": json.dumps(args)}
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [{"id": call_id, "type": "function", "function": function}],
    }


def fan_out(name, count):
    """One assistant message that calls `name` `count` times (ids c0..c<count-1>)."""
    message = call("c0", name)
    message["tool_calls"] = [
        {"id": f"c{i}", "type": "function", "function": {"name": name, "arguments": "{}"}}
        for i in range(count)
    ]
    return message


def result(call_id, content):
    text = content if isinstance(content, str) else json.dumps(content)
    return {"role": "tool", "tool_call_id": call_id, "content": text}


def tool_unit(n, name="get_order_status", content=None, **args):
    cid = f"c{n}"
    return [call(cid, name, **args), result(cid, content or {"success": True, "n": n})]


def refund_unit(n, order_id, amount, status="completed", refund_id=12):
    content = {
        "success": True,
        "refund_id": refund_id,
        "order_id": order_id,
        "refunded": amount,
        "status": status,
    }
    return tool_unit(n, "issue_refund", content, order_id=order_id, amount=float(amount))


def user(text):
    return [{"role": "user", "content": text}]


def assistant(text):
    return [{"role": "assistant", "content": text}]


def conversation(turns):
    """turns x (user, tool call, tool result, assistant reply) = 4 messages each."""
    msgs = [dict(SYSTEM)]
    for n in range(turns):
        msgs += user(f"Question {n} about order E{1000 + n}")
        msgs += tool_unit(n, order_id=f"E{1000 + n}")
        msgs += assistant(f"Answer {n}")
    return msgs


def assert_no_orphans(messages):
    """Every tool message follows its assistant tool-call message (NFR9.4)."""
    for i, msg in enumerate(messages):
        if msg.get("role") != "tool":
            continue
        j = i - 1
        while j >= 0 and messages[j].get("role") == "tool":
            j -= 1
        assert j >= 0 and messages[j].get("tool_calls"), f"orphaned tool result at {i}"
        assert msg["tool_call_id"] in {c["id"] for c in messages[j]["tool_calls"]}


class FakeTools:
    """Looks like McpTools for the policy agent: fixed results, optionally very large."""

    server_of: dict = {}

    def __init__(self, big_every=0):
        self.big_every, self.calls = big_every, 0

    def openai_tools(self):
        return []

    def prepare_args(self, name, args, session_id, customer_email):
        return dict(args)

    async def call(self, name, arguments):
        self.calls += 1
        if self.big_every and self.calls % self.big_every == 0:
            return {"success": True, "blob": "b" * 20000}
        return {"success": True, "order_id": arguments.get("order_id"), "status": "delivered"}


def sixty_turn_script(turns=60):
    script = []
    for n in range(turns):
        script.append(msg_tools(("get_order_status", {"order_id": f"E{1000 + n}"})))
        script.append(msg_text(f"Order E{1000 + n} is delivered."))
    return script


def import_config(budget):
    """Import app.config in a fresh interpreter with MAX_CONTEXT_CHARS set (NFR6.11)."""
    env = {**os.environ, "MAX_CONTEXT_CHARS": budget}
    code = "import app.config as c; print(c.MAX_CONTEXT_CHARS)"
    return subprocess.run(
        [sys.executable, "-c", code], cwd=BACKEND, env=env, capture_output=True, text=True
    )
