"""Unit tests for runtime context-window management and compaction."""

from app.services.context_manager import ContextManager, estimate_tokens


def test_context_manager_keeps_short_conversation_intact():
    cm = ContextManager(max_chars=4000, keep_recent_units=6)
    msgs = [
        {"role": "system", "content": "You are a support agent."},
        {"role": "user", "content": "Where is order E1001?"},
        {"role": "assistant", "content": "Order E1001 was delivered."},
    ]
    fitted = cm.fit_messages(msgs)
    assert fitted == msgs
    assert cm.summary == ""


def test_context_manager_compacts_old_turns_without_breaking_tool_pairs():
    cm = ContextManager(max_chars=450, keep_recent_units=2)
    msgs = [
        {"role": "system", "content": "System prompt."},
        {"role": "user", "content": "Please check order E1001 for me."},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "c1",
                    "type": "function",
                    "function": {"name": "get_order_status", "arguments": '{"order_id":"E1001"}'},
                }
            ],
        },
        {"role": "tool", "tool_call_id": "c1", "content": '{"status":"delivered"}'},
        {"role": "assistant", "content": "Order E1001 is delivered. " + ("x" * 180)},
        {"role": "user", "content": "Now check order E1002 please."},
        {"role": "assistant", "content": "Checking order E1002 now."},
    ]
    fitted = cm.fit_messages(msgs)
    assert fitted[0]["role"] == "system"
    assert "[Earlier conversation summary]" in fitted[1]["content"]
    assert "E1001" in fitted[1]["content"]
    assert "get_order_status" in fitted[1]["content"]
    # Latest unit kept cleanly, no orphaned tool messages
    assert fitted[-2]["content"] == "Now check order E1002 please."
    assert fitted[-1]["content"] == "Checking order E1002 now."
    assert not any(
        m.get("role") == "tool" and not any(prev.get("tool_calls") for prev in fitted[:i])
        for i, m in enumerate(fitted)
    )
    assert estimate_tokens(fitted) > 0
