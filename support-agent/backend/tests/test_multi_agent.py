"""Tests for triage, the checker and the orchestrator.

Like test_agent.py: a scripted stand-in plays the language model, everything else is real.
The scripts list the model's answers IN ORDER across all agents, so reading a script top to
bottom tells you exactly which agent is speaking.
"""
import asyncio
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.checker import build_evidence, code_checks  # noqa: E402
from agent.mcp_tools import McpTools  # noqa: E402
from agent.orchestrator import OFF_TOPIC_REPLY, SupportOrchestrator  # noqa: E402
from agent.triage import run_triage  # noqa: E402
from agent.util import parse_json_object  # noqa: E402
from scripted import make_llm, msg_text, msg_tools  # noqa: E402


def triage_json(intent, order_id=None, urgency="normal", summary="test"):
    return msg_text(json.dumps({"intent": intent, "order_id": order_id,
                                "urgency": urgency, "summary": summary}))


APPROVE = msg_text('{"approved": true, "problems": []}')

# the original pipeline: the model triages every message and reviews every reply
STRICT = {"triage": "model", "checker": "full"}


def step(tool, result, **arguments):
    return {"tool": tool, "arguments": arguments, "result": result}


# ----------------------------------------------------------------- helpers ---

def test_json_is_found_inside_messy_model_output():
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_object('Sure! Here you go: {"a": {"b": 2}} hope that helps') == {"a": {"b": 2}}
    assert parse_json_object("<think>hmm {not json}</think>{\"ok\": true}") == {"ok": True}
    assert parse_json_object("no json here") is None
    assert parse_json_object("[1, 2]") is None
    assert parse_json_object("") is None


# ------------------------------------------------------------------ triage ---

def test_triage_validates_what_the_model_says():
    ask = lambda script, text: asyncio.run(run_triage(make_llm(script), text))

    good = ask([triage_json("refund_request", "e1001", "high", "wants money back")],
               "I want my money back for order E1001 this is fraud")
    assert (good.intent, good.order_id, good.urgency, good.ok) == ("refund_request", "E1001", "high", True)

    made_up = ask([triage_json("order_status", "Z9999")], "Where is my order?")
    assert made_up.order_id is None                    # the customer never wrote it

    substring = ask([triage_json("order_status", "E100")], "Where is my order E1001?")
    assert substring.order_id is None                  # E100 is not E1001

    assert ask([triage_json("wizardry")], "hi").intent == "other"          # unknown intent
    assert ask([msg_text("I think this is a refund")], "hi").ok is False   # not JSON
    fenced = ask([msg_text('```json\n{"intent": "cancel_order", "order_id": null}\n```')], "cancel it")
    assert fenced.intent == "cancel_order" and fenced.urgency == "normal"
    assert ask([triage_json("other", urgency="PANIC")], "hi").urgency == "normal"


# ----------------------------------------------------------- code checks ---

COMPLETED = step("issue_refund", {"success": True, "status": "completed", "refunded": "59.99",
                                  "order_id": "E1001", "refund_id": 3}, order_id="E1001")
PENDING = step("issue_refund", {"success": True, "status": "pending", "refunded": "59.99",
                                "order_id": "E1001", "refund_id": 3}, order_id="E1001")
CANCELLED = step("cancel_order", {"success": True, "cancelled": True, "status": "completed",
                                  "refunded": "15.00", "order_id": "E1005"}, order_id="E1005")
POLICY = step("search_policy", {"success": True, "confident": True, "results": [{
    "source": "returns_and_refunds.md", "heading": "Returns and refunds > Automatic refund limit",
    "text": "Refunds of 100.00 or less are approved automatically."}]}, query="limit")


def check(reply, trace=(), user="Please refund order E1001", intent=None):
    return code_checks(reply, user, list(trace), intent, "ravi@example.com")


def test_clean_replies_pass():
    assert check("Your refund of $59.99 for order E1001 has been completed.", [COMPLETED]) == []
    assert check("Refunds of $100 or less are approved automatically.", [POLICY]) == []
    assert check("I can't find that order for this account.") == []
    assert check("Returns are accepted within 30 days of delivery.") == []        # whole numbers are not checked
    assert check("Please refund 25.00 now.", user="Refund 25.00 please") == []    # customer's own number
    assert check("Your order E1005 has been cancelled.", [CANCELLED], user="cancel E1005") == []
    assert check("Your refund is being processed.", [PENDING]) == []


def test_invented_facts_are_caught():
    assert any("99.99" in p for p in check("I refunded 99.99 to your card.", [COMPLETED]))
    assert any("A9999" in p for p in check("Order A9999 is on its way.", [COMPLETED]))
    assert any("ticket 8" in p for p in check("Your ticket number is 8.", [
        step("create_escalation", {"success": True, "escalation_id": 7})]))
    assert check("Your ticket number is 7.", [step("create_escalation", {"success": True, "escalation_id": 7})]) == []
    assert any("not the customer's" in p for p in check("Contact mina@example.com for details."))
    assert check("We will write to ravi@example.com.") == []


def test_false_completion_claims_are_caught():
    assert any("no refund tool" in p for p in check("Your refund has been completed."))
    assert any("pending" in p for p in check("Your refund of $59.99 has been processed.", [PENDING]))
    assert any("no refund tool" in p for p in check("I've refunded you."))
    assert any("no refund tool" in p for p in check("Your refund of 12.34 has been sent.", user="12.34"))
    assert any("cancel" in p for p in check("Your order E1001 has been cancelled.", [COMPLETED]))
    failed = step("issue_refund", {"success": False, "code": "WINDOW_EXPIRED"})
    assert any("no refund tool" in p for p in check("Your refund is complete.", [failed]))


def test_policy_questions_need_a_policy_lookup():
    assert any("never searched" in p for p in check("Returns take 30 days.", intent="policy_question"))
    assert check("Returns take 30 days.", [POLICY], intent="policy_question") == []
    assert check("Your parcel is late.", intent="delivery_issue") == []


def test_evidence_for_the_model_reviewer_hides_secrets_and_includes_policy():
    text = build_evidence([POLICY, step("get_order_status", {"success": True, "status": "delivered"},
                                        order_id="E1001", customer_email="ravi@example.com",
                                        idempotency_key="agt-secret")])
    assert "Automatic refund limit" in text and "100.00" in text
    assert "get_order_status" in text and "delivered" in text
    assert "ravi@example.com" not in text and "agt-secret" not in text


# ------------------------------------------------ orchestrator, real servers ---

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
            llm = make_llm([
                triage_json("refund_request", order_id),
                msg_tools(("check_refund_eligibility", {"order_id": order_id, "amount": float(total)}),
                          ("issue_refund", {"order_id": order_id, "amount": float(total), "reason": "too small"})),
                msg_text(f"Your refund of {amount} for order {order_id} is complete."),
                APPROVE,
            ])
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
            assert "triage" not in llm.client.requests[0]["messages"][0]["content"].lower().split("customer")[0]

    run(scenario())
    assert db.execute("SELECT count(*) AS n FROM refunds WHERE order_id = %s",
                      (order_id,)).fetchone()["n"] == 1


def test_checker_modes_change_the_number_of_model_calls(fresh_order):
    order_id, email, total = fresh_order()

    async def scenario():
        async with McpTools() as tools:
            def script():
                return [triage_json("order_status", order_id),
                        msg_tools(("get_order_status", {"order_id": order_id})),
                        msg_text(f"Order {order_id} was delivered."), APPROVE]
            counts = {}
            for mode in ("off", "code", "full"):
                bot = SupportOrchestrator(tools, make_llm(script()), email, checker=mode, triage="model")
                turn = await bot.handle(f"Where is order {order_id}?")
                assert turn.stopped == "final"
                counts[mode] = turn.llm_calls
            assert counts == {"off": 3, "code": 3, "full": 4}      # only 'full' pays for the review
            solo = SupportOrchestrator(tools, make_llm([msg_tools(("get_order_status", {"order_id": order_id})),
                                                        msg_text("It was delivered.")]),
                                       email, checker="off", triage="off")
            assert (await solo.handle(f"Where is order {order_id}?")).llm_calls == 2

    run(scenario())


def test_checker_catches_a_made_up_amount_and_the_agent_fixes_it(fresh_order):
    order_id, email, total = fresh_order()
    amount = f"{total:.2f}"

    async def scenario():
        async with McpTools() as tools:
            llm = make_llm([
                triage_json("refund_request", order_id),
                msg_tools(("issue_refund", {"order_id": order_id, "amount": float(total), "reason": "x"})),
                msg_text("I've refunded 12.34 to your card."),               # draft 1: wrong amount
                msg_text(f"Your refund of {amount} for order {order_id} is complete."),   # revision
                APPROVE,
            ])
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
            llm = make_llm([
                triage_json("policy_question"),
                msg_tools(("search_policy", {"query": "return window"})),
                msg_text("You can return items within 60 days of delivery."),
                msg_text('{"approved": false, "problems": [{"quote": "within 60 days", '
                         '"issue": "the policy passages say 30 days"}]}'),
                msg_text("You can return items within 30 days of delivery."),
                APPROVE,
            ])
            bot = SupportOrchestrator(tools, llm, "ravi@example.com", **STRICT)
            turn = await bot.handle("How long do I have to return something?")
            assert turn.revised and turn.stopped == "final"
            assert [v["stage"] for v in turn.verdicts] == ["model", "model"]
            assert turn.verdicts[0]["problems"] == ['"within 60 days": the policy passages say 30 days']
            assert turn.reply == "You can return items within 30 days of delivery."
            assert turn.llm_calls == 6
            # the reviewer was shown the policy passages the agent actually retrieved
            reviewed = llm.client.requests[3]["messages"][-1]["content"]
            assert "DRAFT REPLY" in reviewed and "Return window" in reviewed

    run(scenario())


def test_two_rejections_hand_the_case_to_a_human(db):
    async def scenario():
        async with McpTools() as tools:
            llm = make_llm([
                triage_json("refund_request", "E1011"),
                msg_text("Your refund has been completed."),    # no refund tool was ever called
                msg_text("Your refund is complete, I promise."),  # revision repeats the lie
            ])
            bot = SupportOrchestrator(tools, llm, "omar@example.com", **STRICT)
            turn = await bot.handle("Please refund my order E1011")
            assert turn.stopped == "checker_rejected" and turn.revised
            assert [v["approved"] for v in turn.verdicts] == [False, False]
            ticket = turn.trace[-1]
            assert ticket["tool"] == "create_escalation" and ticket["result"]["success"]
            assert f"ticket number is {ticket['result']['escalation_id']}" in turn.reply
            assert "completed" not in turn.reply          # the false claim never reaches the customer
            return ticket["result"]["escalation_id"]

    ticket_id = run(scenario())
    row = db.execute("SELECT summary FROM escalations WHERE escalation_id = %s", (ticket_id,)).fetchone()
    assert "checker_rejected" in row["summary"] and "refund my order E1011" in row["summary"]
    assert "Internal note" not in row["summary"]          # the triage note must not leak into the ticket


def test_an_unusable_model_reviewer_does_not_block_replies():
    async def scenario():
        async with McpTools() as tools:
            llm = make_llm([triage_json("other"), msg_text("Hello! How can I help?"),
                            msg_text("yes it looks fine"), msg_text("still not json")])
            bot = SupportOrchestrator(tools, llm, "ravi@example.com", **STRICT)
            turn = await bot.handle("Hi")
            assert turn.stopped == "final" and turn.reply == "Hello! How can I help?"
            assert turn.verdicts[0]["approved"] and turn.verdicts[0]["usable"] is False
            assert turn.llm_calls == 4                      # triage, policy, reviewer twice

    run(scenario())


def test_checker_choice_is_validated():
    with pytest.raises(ValueError):
        SupportOrchestrator(None, None, "a@b.co", checker="maybe")


def test_orchestrator_streams_progress_events_for_the_web_ui(fresh_order):
    """The web UI shows each step live: triage, the policy agent's tool calls, the checker."""
    order_id, email, _ = fresh_order()

    async def scenario():
        async with McpTools() as tools:
            llm = make_llm([triage_json("order_status", order_id),
                            msg_tools(("get_order_status", {"order_id": order_id})),
                            msg_text(f"Order {order_id} was delivered."), APPROVE])
            events = []
            turn = await SupportOrchestrator(tools, llm, email, **STRICT).handle(
                f"Where is order {order_id}?", on_event=events.append)
            assert turn.stopped == "final" and turn.error is None
            kinds = [e["type"] for e in events]
            assert kinds == ["stage", "triage", "stage", "thinking", "tool_start", "tool_end",
                             "thinking", "stage", "check"]
            stages = [e["agent"] for e in events if e["type"] == "stage"]
            assert stages == ["triage", "policy", "checker"]
            assert events[1]["intent"] == "order_status" and events[1]["order_id"] == order_id
            assert events[-1]["approved"] and events[-1]["stage"] == "model"

            # a broken observer must never break the conversation
            def broken(event):
                raise RuntimeError("observer bug")
            llm = make_llm([triage_json("off_topic")])
            turn = await SupportOrchestrator(tools, llm, email, **STRICT).handle("poem please", on_event=broken)
            assert turn.stopped == "off_topic"

    run(scenario())


def test_cost_count_ignores_other_chats_sharing_the_same_model():
    """The web UI shares one LLM between chats: a turn must count only its own calls."""
    llm = make_llm([], default=msg_text('{"intent": "off_topic"}'))

    async def scenario():
        bot = SupportOrchestrator(tools=FakeTools(), llm=llm, customer_email="ravi@example.com", **STRICT)
        other_chat = asyncio.to_thread(llm.complete, [{"role": "user", "content": "hi"}])
        turn, _ = await asyncio.gather(bot.handle("poem please"), other_chat)
        assert turn.stopped == "off_topic" and turn.llm_calls == 1
        assert llm.calls == 2

    run(scenario())


class FakeTools:
    def openai_tools(self):
        return []
