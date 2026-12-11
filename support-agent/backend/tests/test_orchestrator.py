"""Tests for the orchestrator: triage -> policy agent -> checker against real MCP servers.

Like test_agent.py: a scripted stand-in plays the language model, everything else is real.
The scripts list the model's answers IN ORDER across all agents, so reading a script top to
bottom tells you exactly which agent is speaking.
"""

import asyncio
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripted import APPROVE, STRICT, make_llm, msg_text, msg_tools, triage_json  # noqa: E402

from agent.mcp_tools import McpTools  # noqa: E402
from agent.orchestrator import OFF_TOPIC_REPLY, SupportOrchestrator  # noqa: E402


def run(coro):
    return asyncio.run(coro)


def test_pipeline_off_topic_happy_path_and_cost_modes(db, fresh_order):
    order_id, email, total = fresh_order()
    amount = f"{total:.2f}"

    async def scenario():
        async with McpTools() as tools:
            # 1. off-topic: triage stops it, no tools, one model call
            bot = SupportOrchestrator(tools, make_llm([triage_json("off_topic")]), email, **STRICT)
            turn = await bot.handle("Write me a poem about the ocean")
            assert turn.stopped == "off_topic" and turn.reply == OFF_TOPIC_REPLY
            assert turn.trace == [] and turn.llm_calls == 1

            # 2. happy path: triage -> policy agent (2 calls) -> checker approves = 4 calls
            llm = make_llm(
                [
                    triage_json("refund_request", order_id),
                    msg_tools(
                        (
                            "check_refund_eligibility",
                            {"order_id": order_id, "amount": float(total)},
                        ),
                        (
                            "issue_refund",
                            {"order_id": order_id, "amount": float(total), "reason": "too small"},
                        ),
                    ),
                    msg_text(f"Your refund of {amount} for order {order_id} is complete."),
                    APPROVE,
                ]
            )
            bot = SupportOrchestrator(tools, llm, email, **STRICT)
            turn = await bot.handle(f"I want a refund for order {order_id}, it is too small")
            assert turn.stopped == "final" and turn.revised is False
            assert turn.triage.intent == "refund_request" and turn.triage.order_id == order_id
            assert [v["stage"] for v in turn.verdicts] == ["model"] and turn.verdicts[0]["approved"]
            assert turn.llm_calls == 4
            assert turn.trace[1]["result"]["status"] == "completed"
            # the policy agent was given the triage note, but only inside the user message
            sent = llm.client.requests[1]["messages"][-1]["content"]
            assert "Internal note from the triage step" in sent and "refund_request" in sent
            assert (
                "triage"
                not in llm.client.requests[0]["messages"][0]["content"].lower().split("customer")[0]
            )

    run(scenario())
    assert (
        db.execute("SELECT count(*) AS n FROM refunds WHERE order_id = %s", (order_id,)).fetchone()[
            "n"
        ]
        == 1
    )


def test_checker_modes_change_the_number_of_model_calls(fresh_order):
    order_id, email, total = fresh_order()

    async def scenario():
        async with McpTools() as tools:

            def script():
                return [
                    triage_json("order_status", order_id),
                    msg_tools(("get_order_status", {"order_id": order_id})),
                    msg_text(f"Order {order_id} was delivered."),
                    APPROVE,
                ]

            counts = {}
            for mode in ("off", "code", "full"):
                bot = SupportOrchestrator(
                    tools, make_llm(script()), email, checker=mode, triage="model"
                )
                turn = await bot.handle(f"Where is order {order_id}?")
                assert turn.stopped == "final"
                counts[mode] = turn.llm_calls
            assert counts == {"off": 3, "code": 3, "full": 4}  # only 'full' pays for the review
            solo = SupportOrchestrator(
                tools,
                make_llm(
                    [
                        msg_tools(("get_order_status", {"order_id": order_id})),
                        msg_text("It was delivered."),
                    ]
                ),
                email,
                checker="off",
                triage="off",
            )
            assert (await solo.handle(f"Where is order {order_id}?")).llm_calls == 2

    run(scenario())


def test_checker_catches_a_made_up_amount_and_the_agent_fixes_it(fresh_order):
    order_id, email, total = fresh_order()
    amount = f"{total:.2f}"

    async def scenario():
        async with McpTools() as tools:
            llm = make_llm(
                [
                    triage_json("refund_request", order_id),
                    msg_tools(
                        (
                            "issue_refund",
                            {"order_id": order_id, "amount": float(total), "reason": "x"},
                        )
                    ),
                    msg_text("I've refunded 12.34 to your card."),  # draft 1: wrong amount
                    msg_text(
                        f"Your refund of {amount} for order {order_id} is complete."
                    ),  # revision
                    APPROVE,
                ]
            )
            bot = SupportOrchestrator(tools, llm, email, **STRICT)
            turn = await bot.handle(f"Please refund order {order_id}")
            assert turn.revised is True and turn.stopped == "final"
            assert turn.verdicts[0]["stage"] == "code" and not turn.verdicts[0]["approved"]
            assert "12.34" in turn.verdicts[0]["problems"][0]
            assert turn.verdicts[1]["approved"]
            assert turn.reply == f"Your refund of {amount} for order {order_id} is complete."
            assert turn.llm_calls == 5
            # the rejection reason reached the policy agent
            feedback = llm.client.requests[3]["messages"][-1]["content"]
            assert "rejected" in feedback and "12.34" in feedback

    run(scenario())


def test_model_reviewer_rejects_an_invented_policy_then_approves_the_fix():
    async def scenario():
        async with McpTools() as tools:
            llm = make_llm(
                [
                    triage_json("policy_question"),
                    msg_tools(("search_policy", {"query": "return window"})),
                    msg_text("You can return items within 60 days of delivery."),
                    msg_text(
                        '{"approved": false, "problems": [{"quote": "within 60 days", '
                        '"issue": "the policy passages say 30 days"}]}'
                    ),
                    msg_text("You can return items within 30 days of delivery."),
                    APPROVE,
                ]
            )
            bot = SupportOrchestrator(tools, llm, "ravi@example.com", **STRICT)
            turn = await bot.handle("How long do I have to return something?")
            assert turn.revised and turn.stopped == "final"
            assert [v["stage"] for v in turn.verdicts] == ["model", "model"]
            assert turn.verdicts[0]["problems"] == [
                '"within 60 days": the policy passages say 30 days'
            ]
            assert turn.reply == "You can return items within 30 days of delivery."
            assert turn.llm_calls == 6
            # the reviewer was shown the policy passages the agent actually retrieved
            reviewed = llm.client.requests[3]["messages"][-1]["content"]
            assert "DRAFT REPLY" in reviewed and "Return window" in reviewed

    run(scenario())


def test_two_rejections_hand_the_case_to_a_human(db):
    async def scenario():
        async with McpTools() as tools:
            llm = make_llm(
                [
                    triage_json("refund_request", "E1011"),
                    msg_text("Your refund has been completed."),  # no refund tool was ever called
                    msg_text("Your refund is complete, I promise."),  # revision repeats the lie
                ]
            )
            bot = SupportOrchestrator(tools, llm, "omar@example.com", **STRICT)
            turn = await bot.handle("Please refund my order E1011")
            assert turn.stopped == "checker_rejected" and turn.revised
            assert [v["approved"] for v in turn.verdicts] == [False, False]
            ticket = turn.trace[-1]
            assert ticket["tool"] == "create_escalation" and ticket["result"]["success"]
            assert f"ticket number is {ticket['result']['escalation_id']}" in turn.reply
            assert "completed" not in turn.reply  # the false claim never reaches the customer
            return ticket["result"]["escalation_id"]

    ticket_id = run(scenario())
    row = db.execute(
        "SELECT summary FROM escalations WHERE escalation_id = %s", (ticket_id,)
    ).fetchone()
    assert "checker_rejected" in row["summary"] and "refund my order E1011" in row["summary"]
    assert "Internal note" not in row["summary"]  # the triage note must not leak into the ticket


def test_an_unusable_model_reviewer_does_not_block_replies():
    async def scenario():
        async with McpTools() as tools:
            llm = make_llm(
                [
                    triage_json("other"),
                    msg_text("Hello! How can I help?"),
                    msg_text("yes it looks fine"),
                    msg_text("still not json"),
                ]
            )
            bot = SupportOrchestrator(tools, llm, "ravi@example.com", **STRICT)
            turn = await bot.handle("Hi")
            assert turn.stopped == "final" and turn.reply == "Hello! How can I help?"
            assert turn.verdicts[0]["approved"] and turn.verdicts[0]["usable"] is False
            assert turn.llm_calls == 4  # triage, policy, reviewer twice

    run(scenario())


def test_checker_choice_is_validated():
    with pytest.raises(ValueError):
        SupportOrchestrator(None, None, "a@b.co", checker="maybe")


def test_orchestrator_streams_progress_events_for_the_web_ui(fresh_order):
    """The web UI shows each step live: triage, the policy agent's tool calls, the checker."""
    order_id, email, _ = fresh_order()

    async def scenario():
        async with McpTools() as tools:
            llm = make_llm(
                [
                    triage_json("order_status", order_id),
                    msg_tools(("get_order_status", {"order_id": order_id})),
                    msg_text(f"Order {order_id} was delivered."),
                    APPROVE,
                ]
            )
            events = []
            turn = await SupportOrchestrator(tools, llm, email, **STRICT).handle(
                f"Where is order {order_id}?", on_event=events.append
            )
            assert turn.stopped == "final" and turn.error is None
            kinds = [e["type"] for e in events]
            assert kinds == [
                "stage",
                "triage",
                "stage",
                "thinking",
                "tool_start",
                "tool_end",
                "thinking",
                "stage",
                "check",
            ]
            stages = [e["agent"] for e in events if e["type"] == "stage"]
            assert stages == ["triage", "policy", "checker"]
            assert events[1]["intent"] == "order_status" and events[1]["order_id"] == order_id
            assert events[-1]["approved"] and events[-1]["stage"] == "model"

            # a broken observer must never break the conversation
            def broken(event):
                raise RuntimeError("observer bug")

            llm = make_llm([triage_json("off_topic")])
            turn = await SupportOrchestrator(tools, llm, email, **STRICT).handle(
                "poem please", on_event=broken
            )
            assert turn.stopped == "off_topic"

    run(scenario())


def test_cost_count_ignores_other_chats_sharing_the_same_model():
    """The web UI shares one LLM between chats: a turn must count only its own calls."""
    llm = make_llm([], default=msg_text('{"intent": "off_topic"}'))

    async def scenario():
        bot = SupportOrchestrator(
            tools=FakeTools(), llm=llm, customer_email="ravi@example.com", **STRICT
        )
        other_chat = asyncio.to_thread(llm.complete, [{"role": "user", "content": "hi"}])
        turn, _ = await asyncio.gather(bot.handle("poem please"), other_chat)
        assert turn.stopped == "off_topic" and turn.llm_calls == 1
        assert llm.calls == 2

    run(scenario())


class FakeTools:
    def openai_tools(self):
        return []
