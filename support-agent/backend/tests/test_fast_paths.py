"""Tests for the fast defaults ('auto' triage and checker) and the fixes found in live testing.

Like test_multi_agent.py: a scripted stand-in plays the language model, everything else is real.
"""

import asyncio
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripted import APPROVE, STRICT, make_llm, msg_text, msg_tools, step, triage_json  # noqa: E402

from agent.checker import code_checks, verified_problems  # noqa: E402
from agent.mcp_tools import McpTools  # noqa: E402
from agent.orchestrator import SupportOrchestrator  # noqa: E402
from agent.triage import rule_triage  # noqa: E402


def run(coro):
    return asyncio.run(coro)


def check(reply, trace=(), user="Please refund order E1001", intent=None):
    return code_checks(reply, user, list(trace), intent, "ravi@example.com")


# ------------------------------------------------------------ rule triage ---


def test_rule_triage_handles_the_clear_cases_without_a_model():
    cases = {
        "I want to return order E1001, it doesn’t fit": ("refund_request", "E1001"),
        "Where is my order E1001?": ("delivery_issue", "E1001"),
        "What is your return policy for gift cards?": ("policy_question", None),
        "How long do I have to return something?": ("policy_question", None),
        "Cancel E1005 please": ("cancel_order", "E1005"),
        "I want to speak to a human": ("human_request", None),
        "What's the status of E1002?": ("order_status", "E1002"),
        "thanks!": ("other", None),
    }
    for text, (intent, order_id) in cases.items():
        found = rule_triage(text)
        assert found is not None, text
        assert (found.intent, found.order_id, found.source) == (intent, order_id, "rules"), text
    assert rule_triage("This is fraud, refund E1001 now").urgency == "high"
    assert rule_triage("My tracking TRK7770381816 shows nothing").order_id is None
    # the rules give up on what they cannot tell: the model decides those
    assert rule_triage("Write me a poem about the ocean") is None
    assert rule_triage("what's the capital of France?") is None


# ---------------------------------------------------------------- checker ---


def test_rejections_must_quote_the_draft():
    draft = "Your refund of 59.99 was completed on 23 November. You can also get store credit."
    echoed_rules = [
        "states a policy, rule, deadline, fee or limit that is not in the policy passages"
    ]
    assert verified_problems(echoed_rules, draft) == []  # plain strings point at nothing
    assert verified_problems([{"quote": "a 10% discount", "issue": "not offered"}], draft) == []
    assert verified_problems([{"quote": "store credit", "issue": ""}], draft) == []  # no reason
    kept = verified_problems(
        [{"quote": "you can also get  STORE credit", "issue": "not in policy"}], draft
    )
    assert kept == ['"you can also get  STORE credit": not in policy']


def test_an_earlier_refund_backs_an_already_refunded_reply():
    """The E1001 bug: an order refunded in an earlier session counted as a made-up refund."""
    order_status = step(
        "get_order_status",
        {
            "success": True,
            "order_id": "E1001",
            "status": "delivered",
            "total": "59.99",
            "refunded": "59.99",
            "remaining_refundable": "0.00",
            "refunds": [{"refund_id": 21, "amount": "59.99", "status": "completed"}],
        },
        order_id="E1001",
    )
    reply = "Order E1001 was delivered, and your refund of 59.99 has already been completed."
    assert check(reply, [order_status], user="I want to return order E1001") == []

    pending = {
        **order_status,
        "result": {
            **order_status["result"],
            "refunds": [{"refund_id": 21, "amount": "59.99", "status": "pending"}],
        },
    }
    assert any("pending" in p for p in check(reply, [pending], user="I want to return order E1001"))

    # what qwen3:8b really wrote next: store credit on a fully refunded order
    live = (
        "It seems that the full refund for order E1001 has already been processed. Since the "
        "remaining refundable amount is $0.00, we can't issue another refund. However, if you'd "
        "like, we can offer you store credit for the full amount of the order, which is $59.99. "
        "Would you like that instead?"
    )
    assert any("store credit" in p for p in check(live, [order_status], user="return E1001"))
    honest = (
        "Order E1001 was delivered, and its full 59.99 has already been refunded, so we "
        "can't issue another refund or store credit."
    )
    assert check(honest, [order_status], user="return E1001") == []
    still_open = {
        **order_status,
        "result": {**order_status["result"], "remaining_refundable": "59.99", "refunds": []},
    }
    assert check("We can offer you a refund or store credit instead.", [still_open]) == []

    cancelled = step(
        "get_order_status", {"success": True, "order_id": "E1005", "status": "cancelled"}
    )
    assert check("Your order E1005 has been cancelled.", [cancelled], user="cancel E1005") == []


def test_a_rejection_that_quotes_nothing_does_not_create_a_ticket(fresh_order):
    """What qwen3:8b really did: 'rejected' twice by copying its rule list -> a needless ticket."""
    order_id, email, _ = fresh_order()
    echo = msg_text(
        '{"approved": false, "problems": ["states a policy, rule, deadline, fee or '
        'limit that is not in the policy passages"]}'
    )

    async def scenario():
        async with McpTools() as tools:
            llm = make_llm(
                [
                    triage_json("order_status", order_id),
                    msg_tools(("get_order_status", {"order_id": order_id})),
                    msg_text(f"Order {order_id} was delivered."),
                    echo,
                    echo,
                ]
            )
            turn = await SupportOrchestrator(tools, llm, email, **STRICT).handle(
                f"Where is {order_id}?"
            )
            assert turn.stopped == "final" and not turn.revised
            assert turn.verdicts[0]["approved"] and turn.verdicts[0]["usable"] is False
            assert all(s["tool"] != "create_escalation" for s in turn.trace)

    run(scenario())


# ---------------------------------------------------- orchestrator, 'auto' ---


def test_auto_mode_return_of_an_already_refunded_order(fresh_order):
    """A return request for an order refunded earlier: rules triage, no model review, 2 calls."""
    order_id, email, total = fresh_order()
    amount = f"{total:.2f}"

    async def scenario():
        async with McpTools() as tools:
            # an earlier chat refunded the order in full
            first = SupportOrchestrator(
                tools,
                make_llm(
                    [
                        msg_tools(
                            (
                                "issue_refund",
                                {"order_id": order_id, "amount": float(total), "reason": "x"},
                            )
                        ),
                        msg_text("Done."),
                    ]
                ),
                email,
                checker="off",
                triage="off",
            )
            assert (await first.handle(f"Refund {order_id}")).trace[0]["result"]["success"]

            llm = make_llm(
                [
                    msg_tools(
                        ("get_order_status", {"order_id": order_id}),
                        ("check_refund_eligibility", {"order_id": order_id}),
                    ),  # no amount
                    msg_text(
                        f"Order {order_id} was delivered, and your refund of {amount} has "
                        f"already been completed, so there is nothing left to refund."
                    ),
                ]
            )
            bot = SupportOrchestrator(tools, llm, email)  # the defaults
            turn = await bot.handle(f"I want to return order {order_id}, it doesn’t fit")
            assert turn.triage.source == "rules" and turn.triage.intent == "refund_request"
            status, eligibility = turn.trace[0]["result"], turn.trace[1]["result"]
            assert [r["status"] for r in status["refunds"]] == ["completed"]
            assert eligibility["code"] == "EXCEEDS_BALANCE"  # checked without an amount
            assert turn.stopped == "final"
            assert turn.verdicts == [{"stage": "code", "approved": True, "problems": []}]
            assert turn.llm_calls == 2  # just the policy agent

    run(scenario())


def test_eligibility_without_an_amount_checks_the_full_remaining_amount(fresh_order):
    order_id, email, total = fresh_order()

    async def scenario():
        async with McpTools() as tools:
            sent = tools.prepare_args(
                "check_refund_eligibility", {"order_id": order_id}, "s", email
            )
            result = await tools.call("check_refund_eligibility", sent)
            assert result["eligible"] and result["amount"] == f"{total:.2f}"

    run(scenario())


def test_auto_mode_reviews_policy_answers_only(fresh_order):
    order_id, email, _ = fresh_order()

    async def scenario():
        async with McpTools() as tools:
            llm = make_llm(
                [
                    msg_tools(("get_order_status", {"order_id": order_id})),
                    msg_text(f"Order {order_id} was delivered."),
                ]
            )
            turn = await SupportOrchestrator(tools, llm, email).handle(
                f"Where is order {order_id}?"
            )
            assert turn.llm_calls == 2 and turn.verdicts[0]["stage"] == "code"

            llm = make_llm(
                [
                    msg_tools(("search_policy", {"query": "return window"})),
                    msg_text("You can return items within 30 days of delivery."),
                    APPROVE,
                ]
            )
            turn = await SupportOrchestrator(tools, llm, email).handle(
                "How long do I have to return something?"
            )
            assert turn.triage.intent == "policy_question" and turn.triage.source == "rules"
            assert turn.llm_calls == 3 and turn.verdicts[0]["stage"] == "model"

            # an unclear message: the model triages it
            llm = make_llm([triage_json("off_topic")])
            turn = await SupportOrchestrator(tools, llm, email).handle(
                "Write me a poem about the sea"
            )
            assert turn.stopped == "off_topic" and turn.llm_calls == 1

    run(scenario())


def test_follow_up_replies_may_use_what_earlier_turns_established(fresh_order):
    order_id, email, total = fresh_order()
    amount = f"{total:.2f}"

    async def scenario():
        async with McpTools() as tools:
            llm = make_llm(
                [
                    msg_tools(
                        (
                            "issue_refund",
                            {"order_id": order_id, "amount": float(total), "reason": "x"},
                        )
                    ),
                    msg_text(f"Your refund of {amount} for order {order_id} is complete."),
                    msg_text(
                        f"Yes, your refund of {amount} has been completed."
                    ),  # turn 2, no tools
                ]
            )
            bot = SupportOrchestrator(tools, llm, email)
            assert (await bot.handle(f"Please refund order {order_id}")).stopped == "final"
            turn = await bot.handle("So is my money back?")
            assert turn.trace == [] and turn.stopped == "final"
            assert turn.verdicts[0]["approved"], turn.verdicts

    run(scenario())


def test_orchestrator_modes_are_validated():
    with pytest.raises(ValueError):
        SupportOrchestrator(None, None, "a@b.co", triage="sometimes")
