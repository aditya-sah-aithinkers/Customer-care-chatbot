"""Context bounds and the fact-keeping summary (u4: FR6.1, FR6.2; BR1.1-BR1.3, BR2.1, BR2.2;
NFR6.1-NFR6.3, NFR6.11, NFR9.4, NFR9.8)."""

import asyncio
import logging

import pytest
from context_helpers import (
    MARKER_ROOM,
    RESULTS,
    SYSTEM,
    FakeTools,
    assert_no_orphans,
    assistant,
    call,
    conversation,
    fan_out,
    import_config,
    payload_chars,
    refund_unit,
    result,
    sixty_turn_script,
    tool_unit,
    user,
)
from scripted import make_llm, msg_text

from agent.context_manager import (
    OMITTED_RESULT,
    ContextConfigError,
    ContextManager,
    SummaryFacts,
    budget_from_env,
    truncate_tool_result,
)
from agent.policy_agent import PolicyAgent

# ------------------------------------------------------------------ BR1.2 tool results


def test_long_tool_result_is_cut_with_marker():
    cut = truncate_tool_result("x" * 20000)
    assert cut == "x" * 4000 + "[truncated: 16000 more characters]"


def test_tool_result_at_the_limit_is_unchanged():
    text = "y" * 4000
    assert truncate_tool_result(text) == text
    assert truncate_tool_result("") == ""


# ------------------------------------------------------------------ BR1.1 history bound


def test_trim_history_keeps_at_most_50_messages_and_whole_units():
    cm = ContextManager()
    msgs = conversation(60)  # 240 messages besides the system prompt
    out = cm.trim_history(msgs)
    assert out is msgs and msgs[0] == SYSTEM
    assert len(msgs) - 1 <= 50
    assert msgs[1]["role"] != "tool"
    assert_no_orphans(msgs)
    # what left the history is in the summary
    assert "E1000" in cm.summary and "get_order_status" in cm.summary


def test_trim_history_keeps_a_single_large_unit_whole():
    cm = ContextManager()
    msgs = [dict(SYSTEM), fan_out("t", 54)] + [result(f"c{i}", {"i": i}) for i in range(54)]
    cm.trim_history(msgs)
    assert len(msgs) == 56
    assert_no_orphans(msgs)


def test_trim_history_leaves_a_short_history_alone():
    cm = ContextManager()
    msgs = conversation(3)
    before = [dict(m) for m in msgs]
    cm.trim_history(msgs)
    assert msgs == before and cm.summary == ""


# ------------------------------------------------------------------ BR1.3 payload budget


def test_fit_messages_stays_within_budget_and_trims_history():
    cm = ContextManager(max_chars=8000, keep_recent_units=1000)
    msgs = conversation(12)
    for m in msgs:
        if m["role"] == "tool":
            m["content"] = truncate_tool_result("z" * 20000)
    length_before = len(msgs)
    payload = cm.fit_messages(msgs)
    assert payload_chars(payload) <= 8000
    assert len(msgs) < length_before  # eviction removed units from the history too
    assert payload[0] == SYSTEM and "[Earlier conversation summary]" in payload[1]["content"]
    assert_no_orphans(payload)
    assert payload_chars(cm.fit_messages(msgs)) <= 8000  # and the next payload fits too


def test_newest_unit_alone_over_budget_is_cut_until_it_fits():
    cm = ContextManager(max_chars=8000)
    results = [result(f"c{i}", truncate_tool_result("p" * 5000)) for i in range(40)]
    msgs = [dict(SYSTEM), fan_out("search_policy", 40)] + results
    payload = cm.fit_messages(msgs)
    assert payload_chars(payload) <= 8000
    tool_texts = [m["content"] for m in payload if m["role"] == "tool"]
    assert len(tool_texts) == 40  # nothing is orphaned or removed
    assert tool_texts[0] == OMITTED_RESULT  # the oldest results go first
    kept = [t for t in tool_texts if t != OMITTED_RESULT]
    assert kept and all(t.startswith("p" * 200 + "[truncated:") for t in kept)
    assert len(msgs[2]["content"]) > 4000  # the history itself keeps the 4,000-character result


def test_eviction_logs_at_debug(caplog):
    caplog.set_level(logging.DEBUG, logger="agent.context_manager")
    ContextManager(max_chars=8000, keep_recent_units=2).fit_messages(conversation(5))
    lines = [r.getMessage() for r in caplog.records if r.levelno == logging.DEBUG]
    assert any(line.startswith("component=context event=evicted units=") for line in lines)
    assert any("summary_chars=" in line for line in lines)


# ------------------------------------------------------------------ BR2.1 facts


def test_structured_tool_results_become_facts():
    facts = SummaryFacts()
    facts.fold_units(
        [
            tool_unit(1, "issue_refund", RESULTS["refund_e2001"], order_id="E2001"),
            tool_unit(2, "issue_store_credit", RESULTS["credit_e2002"], order_id="E2002"),
            tool_unit(3, "create_escalation", RESULTS["ticket_9_open"], order_id="E2003"),
            tool_unit(4, "get_refund_status", RESULTS["refund_e2004"], refund_id=14),
            tool_unit(5, "get_ticket_status", RESULTS["ticket_9_closed"], escalation_id=9),
            tool_unit(6, "issue_refund", RESULTS["refund_denied"], order_id="E2005", amount=500),
        ]
    )
    text = facts.render()
    assert "Refund: order E2001, 10.00, completed (refund 12)" in text
    assert "Store credit: order E2002, 15.00, issued (credit 5)" in text
    assert "Refund: order E2004, 4.50, pending (refund 14)" in text
    assert "Ticket 9: closed (order E2003)" in text  # the later status replaces the earlier
    assert text.count("Ticket 9") == 1
    assert "Refund: order E2005, 500.00, failed: EXCEEDS_BALANCE" in text


def test_fr62_example_keeps_order_amount_outcome_and_ticket():
    cm = ContextManager(max_chars=8000, keep_recent_units=1)
    msgs = [dict(SYSTEM)] + user("Refund 25.00 on order E10042 please")
    msgs += refund_unit(1, "E10042", "25.00")
    msgs += tool_unit(2, "create_escalation", RESULTS["ticket_7_open"], order_id="E10042")
    msgs += assistant("Your refund of 25.00 is complete. Ticket 7.")
    cm.fit_messages(msgs)
    summary = cm.summary
    assert "E10042" in summary and "25.00" in summary
    assert "completed" in summary and "Ticket 7" in summary


def test_text_facts_are_kept():
    facts = SummaryFacts()
    said = "Order E10042 was $25.00 and E5555 was 3.10, see ticket 7"
    facts.fold_units([user(said), assistant("I opened escalation 12 and T-8 for you.")])
    text = facts.render()
    for part in ("E10042", "E5555", "25.00", "3.10", "Ticket 7", "Ticket 12", "Ticket 8"):
        assert part in text
    assert "$25.00" not in text.split("Notes:")[0]  # amounts are normalised


def test_ticket_phrasings_the_agent_uses_are_kept():
    facts = SummaryFacts()
    facts.fold_text("Your ticket number is 7. Your ticket is 8. Ticket: 9. ticket #10")
    text = facts.render()
    for ticket in ("Ticket 7", "Ticket 8", "Ticket 9", "Ticket 10"):
        assert ticket in text


def test_facts_carry_over_two_folds():
    cm = ContextManager(max_chars=8000, keep_recent_units=1)
    msgs = [dict(SYSTEM)] + user("order E3001") + refund_unit(1, "E3001", "9.99")
    msgs += assistant("done")
    cm.fit_messages(msgs)
    msgs += user("and E3002?") + assistant("ok")
    cm.fit_messages(msgs)
    assert "Refund: order E3001, 9.99, completed (refund 12)" in cm.summary
    assert "E3002" in cm.summary


def test_ignores_internal_messages_and_unreadable_results():
    facts = SummaryFacts()
    unreadable = [call("c1", "issue_refund", order_id="E4001"), result("c1", "not json E4002")]
    facts.fold_units([user("[Internal review, not from the customer] E9999 bad"), unreadable])
    text = facts.render()
    assert "Internal" not in text
    assert "E4002" in text  # still read as text


# ------------------------------------------------------------------ BR2.2 cap


def test_summary_cap_drops_notes_then_plain_then_oldest_facts():
    facts = SummaryFacts()
    units = []
    for n in range(80):
        units.append(user(f"Long question number {n} " + "w" * 100))
        units.append(refund_unit(n, f"E{5000 + n}", f"{n}.25", refund_id=n))
        units.append(assistant(f"Amount {n}.75 for E{7000 + n}"))
    facts.fold_units(units)
    text = facts.render(cap=2000)
    assert len(text) <= 2000
    assert "Customer asked" not in text  # notes go first
    assert "earlier facts omitted" in text
    assert "Refund: order E5079" in text  # the newest refund stays
    assert "Refund: order E5000," not in text  # the oldest refund went


def test_one_fact_longer_than_the_cap_keeps_the_omitted_line():
    facts = SummaryFacts()
    facts.fold_units([refund_unit(1, "E6001", "1.00", refund_id=1)])
    facts.fold_text("ticket 2")
    facts.events[("ticket", "2")] = "Ticket 2: " + "x" * 3000  # one oversized fact
    text = facts.render(cap=2000)
    assert len(text) <= 2000
    assert text.endswith(" earlier facts omitted)")  # what went is still counted
    assert "Refund: order E6001" not in text  # the older fact went first
    assert "Ticket 2: xxx" in text


def test_small_summary_keeps_notes():
    facts = SummaryFacts()
    facts.fold_units([user("Where is E1234?")])
    text = facts.render()
    assert "Customer asked: Where is E1234?" in text
    assert "omitted" not in text


def test_fold_turns_builds_summary_from_stored_turns():
    facts = SummaryFacts()
    refund = "Your refund of 25.00 is complete. Ticket 7."
    facts.fold_turns(
        [
            {"user_message": "refund order E10042", "assistant_reply": refund},
            {"user_message": "thanks", "assistant_reply": "You're welcome."},
        ]
    )
    text = facts.render()
    assert "E10042" in text and "25.00" in text and "Ticket 7" in text
    assert "Customer asked: refund order E10042" in text
    assert "Assistant replied: You're welcome." in text
    assert SummaryFacts().render() == ""


def test_seeded_summary_text_is_kept():
    cm = ContextManager(summary="[Earlier conversation summary]\nRefund: order E1, 1.00, completed")
    payload = cm.fit_messages([dict(SYSTEM)] + user("hi"))
    assert "Refund: order E1, 1.00, completed" in payload[1]["content"]


# ------------------------------------------------------------------ NFR6.11 budget


def test_budget_from_env_default_and_minimum():
    assert budget_from_env({}) == 28000
    assert budget_from_env({"MAX_CONTEXT_CHARS": "9000"}) == 9000
    with pytest.raises(ContextConfigError) as low:
        budget_from_env({"MAX_CONTEXT_CHARS": "5000"})
    assert "MAX_CONTEXT_CHARS" in str(low.value) and "8000" in str(low.value)
    with pytest.raises(ContextConfigError):
        budget_from_env({"MAX_CONTEXT_CHARS": "lots"})


def test_app_config_refuses_a_too_small_budget_at_start_up():
    refused = import_config("5000")
    assert refused.returncode != 0
    assert "ContextConfigError" in refused.stderr
    assert "MAX_CONTEXT_CHARS" in refused.stderr and "8000" in refused.stderr
    accepted = import_config("9000")
    assert accepted.returncode == 0, accepted.stderr
    assert accepted.stdout.strip() == "9000"


# ------------------------------------------------------------------ PolicyAgent wiring


def test_policy_agent_history_and_payloads_stay_bounded_over_60_turns(monkeypatch):
    monkeypatch.setenv("KEEP_RECENT_MESSAGES", "1000")  # only the 50-message bound applies
    monkeypatch.delenv("MAX_CONTEXT_CHARS", raising=False)
    llm = make_llm(sixty_turn_script())
    agent = PolicyAgent(FakeTools(big_every=7), llm, "ravi@example.com")

    async def chat():
        for n in range(60):
            answer = await agent.ask(f"Where is order E{1000 + n}?")
            assert answer.stopped == "final"
            assert len(agent.messages) <= 51
            assert_no_orphans(agent.messages)

    asyncio.run(chat())
    requests = llm.client.requests
    assert len(requests) == 120
    for request in requests:
        assert payload_chars(request["messages"]) <= 28000
        assert_no_orphans(request["messages"])
        tools = [m["content"] for m in request["messages"] if m["role"] == "tool"]
        assert all(len(text) <= 4000 + MARKER_ROOM for text in tools)
    assert any("[truncated: " in m["content"] for r in requests for m in r["messages"])
    assert "E1000" in agent.context_manager.summary


def test_policy_agent_seeded_summary_is_in_the_first_payload():
    seeded = "[Earlier conversation summary]\nRefund: order E10042, 25.00, completed (refund 3)"
    llm = make_llm([msg_text("It is complete.")])
    agent = PolicyAgent(FakeTools(), llm, "ravi@example.com", summary=seeded)
    asyncio.run(agent.ask("is my refund done?"))
    first = llm.client.requests[0]["messages"]
    assert first[1]["role"] == "system"
    assert "Refund: order E10042, 25.00, completed (refund 3)" in first[1]["content"]


def test_policy_agent_refuses_a_too_small_budget(monkeypatch):
    monkeypatch.setenv("MAX_CONTEXT_CHARS", "5000")
    with pytest.raises(ContextConfigError):
        PolicyAgent(FakeTools(), make_llm([]), "ravi@example.com")
