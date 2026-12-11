"""Tests for triage and the checker's code checks.

Like test_agent.py: a scripted stand-in plays the language model, everything else is real.
The orchestrator tests that run the whole pipeline against real servers are in
test_orchestrator.py.
"""

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripted import make_llm, msg_text, step, triage_json  # noqa: E402

from agent.checker import build_evidence, code_checks  # noqa: E402
from agent.triage import run_triage  # noqa: E402
from agent.util import parse_json_object  # noqa: E402

# ----------------------------------------------------------------- helpers ---


def test_json_is_found_inside_messy_model_output():
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_object('Sure! Here you go: {"a": {"b": 2}} hope that helps') == {
        "a": {"b": 2}
    }
    assert parse_json_object('<think>hmm {not json}</think>{"ok": true}') == {"ok": True}
    assert parse_json_object("no json here") is None
    assert parse_json_object("[1, 2]") is None
    assert parse_json_object("") is None


# ------------------------------------------------------------------ triage ---


def test_triage_validates_what_the_model_says():
    def ask(script, text):
        return asyncio.run(run_triage(make_llm(script), text))

    good = ask(
        [triage_json("refund_request", "e1001", "high", "wants money back")],
        "I want my money back for order E1001 this is fraud",
    )
    assert (good.intent, good.order_id, good.urgency, good.ok) == (
        "refund_request",
        "E1001",
        "high",
        True,
    )

    made_up = ask([triage_json("order_status", "Z9999")], "Where is my order?")
    assert made_up.order_id is None  # the customer never wrote it

    substring = ask([triage_json("order_status", "E100")], "Where is my order E1001?")
    assert substring.order_id is None  # E100 is not E1001

    assert ask([triage_json("wizardry")], "hi").intent == "other"  # unknown intent
    assert ask([msg_text("I think this is a refund")], "hi").ok is False  # not JSON
    fenced = ask(
        [msg_text('```json\n{"intent": "cancel_order", "order_id": null}\n```')], "cancel it"
    )
    assert fenced.intent == "cancel_order" and fenced.urgency == "normal"
    assert ask([triage_json("other", urgency="PANIC")], "hi").urgency == "normal"


# ----------------------------------------------------------- code checks ---

COMPLETED = step(
    "issue_refund",
    {
        "success": True,
        "status": "completed",
        "refunded": "59.99",
        "order_id": "E1001",
        "refund_id": 3,
    },
    order_id="E1001",
)
PENDING = step(
    "issue_refund",
    {
        "success": True,
        "status": "pending",
        "refunded": "59.99",
        "order_id": "E1001",
        "refund_id": 3,
    },
    order_id="E1001",
)
CANCELLED = step(
    "cancel_order",
    {
        "success": True,
        "cancelled": True,
        "status": "completed",
        "refunded": "15.00",
        "order_id": "E1005",
    },
    order_id="E1005",
)
POLICY = step(
    "search_policy",
    {
        "success": True,
        "confident": True,
        "results": [
            {
                "source": "returns_and_refunds.md",
                "heading": "Returns and refunds > Automatic refund limit",
                "text": "Refunds of 100.00 or less are approved automatically.",
            }
        ],
    },
    query="limit",
)


def check(reply, trace=(), user="Please refund order E1001", intent=None):
    return code_checks(reply, user, list(trace), intent, "ravi@example.com")


def test_clean_replies_pass():
    assert check("Your refund of $59.99 for order E1001 has been completed.", [COMPLETED]) == []
    assert check("Refunds of $100 or less are approved automatically.", [POLICY]) == []
    assert check("I can't find that order for this account.") == []
    assert (
        check("Returns are accepted within 30 days of delivery.") == []
    )  # whole numbers are not checked
    assert (
        check("Please refund 25.00 now.", user="Refund 25.00 please") == []
    )  # customer's own number
    assert check("Your order E1005 has been cancelled.", [CANCELLED], user="cancel E1005") == []
    assert check("Your refund is being processed.", [PENDING]) == []


def test_invented_facts_are_caught():
    assert any("99.99" in p for p in check("I refunded 99.99 to your card.", [COMPLETED]))
    assert any("A9999" in p for p in check("Order A9999 is on its way.", [COMPLETED]))
    assert any(
        "ticket 8" in p
        for p in check(
            "Your ticket number is 8.",
            [step("create_escalation", {"success": True, "escalation_id": 7})],
        )
    )
    assert (
        check(
            "Your ticket number is 7.",
            [step("create_escalation", {"success": True, "escalation_id": 7})],
        )
        == []
    )
    assert any("not the customer's" in p for p in check("Contact mina@example.com for details."))
    assert check("We will write to ravi@example.com.") == []


def test_false_completion_claims_are_caught():
    assert any("no refund tool" in p for p in check("Your refund has been completed."))
    assert any(
        "pending" in p for p in check("Your refund of $59.99 has been processed.", [PENDING])
    )
    assert any("no refund tool" in p for p in check("I've refunded you."))
    assert any(
        "no refund tool" in p for p in check("Your refund of 12.34 has been sent.", user="12.34")
    )
    assert any("cancel" in p for p in check("Your order E1001 has been cancelled.", [COMPLETED]))
    failed = step("issue_refund", {"success": False, "code": "WINDOW_EXPIRED"})
    assert any("no refund tool" in p for p in check("Your refund is complete.", [failed]))


def test_policy_questions_need_a_policy_lookup():
    assert any(
        "never searched" in p for p in check("Returns take 30 days.", intent="policy_question")
    )
    assert check("Returns take 30 days.", [POLICY], intent="policy_question") == []
    assert check("Your parcel is late.", intent="delivery_issue") == []


def test_evidence_for_the_model_reviewer_hides_secrets_and_includes_policy():
    text = build_evidence(
        [
            POLICY,
            step(
                "get_order_status",
                {"success": True, "status": "delivered"},
                order_id="E1001",
                customer_email="ravi@example.com",
                idempotency_key="agt-secret",
            ),
        ]
    )
    assert "Automatic refund limit" in text and "100.00" in text
    assert "get_order_status" in text and "delivered" in text
    assert "ravi@example.com" not in text and "agt-secret" not in text
