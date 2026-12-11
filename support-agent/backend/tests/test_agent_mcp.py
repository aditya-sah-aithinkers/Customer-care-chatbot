"""Tests for the policy agent loop against real MCP servers: the tool menu, the safety rules.

A scripted stand-in plays the language model (so no API key, no internet, fully repeatable),
but everything else is real: five MCP server processes talking to the test database.
The LLM wrapper's own unit tests are in test_agent.py.
"""

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripted import make_llm, msg_text, msg_tools  # noqa: E402

from agent.llm import LLMError  # noqa: E402
from agent.mcp_tools import McpTools  # noqa: E402
from agent.policy_agent import PolicyAgent  # noqa: E402

# --------------------------------------------- integration: real MCP servers ---


def test_tool_menu_identity_and_bad_calls():
    async def scenario():
        async with McpTools() as tools:
            assert all(state == "up" for state in tools.status.values()), tools.errors
            menu = tools.openai_tools()
            assert len(menu) == 16  # 17 tools, verify_customer is not for the model
            assert "verify_customer" not in {t["function"]["name"] for t in menu}
            assert "verify_customer" in tools.tools  # still served, e.g. for the tool console
            for tool in menu:  # hidden names must not appear in parameters or descriptions
                fn = tool["function"]
                text = json.dumps(fn["parameters"]) + fn["description"]
                assert "customer_email" not in text and "idempotency_key" not in text, fn["name"]
            blob = json.dumps(menu)
            assert '"title"' not in blob and "anyOf" not in blob
            refund = next(t for t in menu if t["function"]["name"] == "issue_refund")["function"]
            assert set(refund["parameters"]["required"]) == {"order_id", "amount", "reason"}
            escalation = next(t for t in menu if t["function"]["name"] == "create_escalation")[
                "function"
            ]
            assert escalation["parameters"]["properties"]["order_id"]["type"] == "string"
            assert "order_id" not in escalation["parameters"].get("required", [])

            # Ravi is signed in. The "model" tries to read Mina's order AS Mina, calls a tool
            # that does not exist, and sends arguments that are not valid JSON.
            llm = make_llm(
                [
                    msg_tools(
                        (
                            "get_order_status",
                            {"order_id": "E1002", "customer_email": "mina@example.com"},
                        ),
                        ("no_such_tool", {}),
                        ("track_shipment", "{not json"),
                    ),
                    msg_text("I cannot find that order for this account."),
                ]
            )
            agent = PolicyAgent(tools, llm, "ravi@example.com")
            result = await agent.ask("Show me order E1002")
            first, unknown, broken = result.trace
            assert first["arguments"]["customer_email"] == "ravi@example.com"  # overwritten by us
            assert first["result"]["code"] == "ORDER_NOT_FOUND"
            assert unknown["result"]["code"] == "UNKNOWN_TOOL"
            assert broken["result"]["code"] == "BAD_ARGUMENTS"
            assert result.stopped == "final" and result.steps == 2
            assert result.reply == "I cannot find that order for this account."
            tool_messages = [m for m in agent.messages if m["role"] == "tool"]
            assert [m["tool_call_id"] for m in tool_messages] == ["call_0", "call_1", "call_2"]
            # the model was shown the tool menu on every request
            assert all(r.get("tools") for r in llm.client.requests)

    asyncio.run(scenario())


def test_refund_flow_with_derived_idempotency_keys(db, fresh_order):
    order_id, email, total = fresh_order()
    amount = float(total)

    async def scenario():
        async with McpTools() as tools:
            llm = make_llm(
                [
                    msg_tools(
                        ("search_policy", {"query": "return policy"}),
                        ("check_refund_eligibility", {"order_id": order_id, "amount": amount}),
                    ),
                    msg_tools(
                        (
                            "issue_refund",
                            {
                                "order_id": order_id,
                                "amount": amount,
                                "reason": "too small",
                                "idempotency_key": "model-made-up",
                            },
                        )
                    ),
                    msg_text("Your refund is complete."),
                    # the customer asks again, the model retries with a reworded reason
                    msg_tools(
                        (
                            "issue_refund",
                            {
                                "order_id": order_id,
                                "amount": amount,
                                "reason": "TOO SMALL, reworded",
                            },
                        )
                    ),
                    msg_text("It was already refunded."),
                ]
            )
            agent = PolicyAgent(tools, llm, email)
            first = await agent.ask("I want to return my order, it is too small")
            search, check, refund = first.trace
            assert search["result"]["success"] and check["result"]["eligible"] is True
            assert refund["result"]["status"] == "completed"
            key = refund["arguments"]["idempotency_key"]
            assert key.startswith("agt-") and key != "model-made-up"

            second = await agent.ask("Please refund it again")
            again = second.trace[0]
            assert again["arguments"]["idempotency_key"] == key  # same request, same key
            assert again["result"]["success"] and again["result"]["duplicate"] is True

    asyncio.run(scenario())
    assert (
        db.execute("SELECT count(*) AS n FROM refunds WHERE order_id = %s", (order_id,)).fetchone()[
            "n"
        ]
        == 1
    )


def test_stuck_agent_and_dead_model_hand_over_to_a_human(db):
    async def scenario():
        async with McpTools() as tools:
            # a model that never stops calling tools
            looping = make_llm([], default=msg_tools(("search_policy", {"query": "again"})))
            agent = PolicyAgent(tools, looping, "sara@example.com", max_steps=3)
            result = await agent.ask("Help me with something confusing")
            assert result.stopped == "max_steps" and result.steps == 3
            assert [t["tool"] for t in result.trace] == ["search_policy"] * 3 + [
                "create_escalation"
            ]
            ticket = result.trace[-1]["result"]
            assert (
                ticket["success"] and f"ticket number is {ticket['escalation_id']}" in result.reply
            )
            summary = db.execute(
                "SELECT summary, customer_email FROM escalations WHERE escalation_id = %s",
                (ticket["escalation_id"],),
            ).fetchone()
            assert (
                "max_steps" in summary["summary"]
                and summary["customer_email"] == "sara@example.com"
            )

            # a model that is unreachable
            dead = make_llm([])
            dead.complete = lambda *a, **k: (_ for _ in ()).throw(LLMError("down"))
            agent = PolicyAgent(tools, dead, "john@example.com")
            result = await agent.ask("Where is my order E1003?")
            assert result.stopped == "llm_error"
            assert (
                result.trace[-1]["tool"] == "create_escalation"
                and result.trace[-1]["result"]["success"]
            )
            assert "ticket number" in result.reply

    asyncio.run(scenario())


def test_agent_reports_progress_events():
    async def scenario():
        async with McpTools() as tools:
            llm = make_llm(
                [
                    msg_tools(("search_policy", {"query": "return window"})),
                    msg_text("You have 30 days."),
                ]
            )
            agent = PolicyAgent(tools, llm, "ravi@example.com")
            events = []
            result = await agent.ask("How long can I return?", on_event=events.append)
            kinds = [e["type"] for e in events]
            assert kinds == ["thinking", "tool_start", "tool_end", "thinking"]
            assert events[1]["server"] == "knowledge" and events[2]["result"]["success"]
            assert result.reply == "You have 30 days."

    asyncio.run(scenario())
