"""Runtime context-window management for multi-turn agent conversations.

Prevents unbounded prompt growth by:
1. Budgeting total character/token size across system prompt, summary, and recent turns.
2. Grouping tool-call assistant messages with their matching tool result messages so
   OpenAI/Gemini tool-call pairing invariants are never broken during compaction.
3. Summarizing evicted turns into a compact structured note rather than silently dropping
   established facts (order IDs, refunds, policy lookups).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

ORDER_ID_RE = re.compile(r"\bE\d{4,}\b")


def estimate_tokens(messages: list[dict]) -> int:
    """Rough ~4-chars-per-token estimate across serialized message content."""
    total_chars = 0
    for msg in messages:
        total_chars += len(str(msg.get("content") or ""))
        if msg.get("tool_calls"):
            total_chars += len(json.dumps(msg["tool_calls"], default=str))
    return max(1, total_chars // 4)


def _group_units(messages: list[dict]) -> list[list[dict]]:
    """Group messages into atomic units so assistant+tool_calls stays with its tool replies."""
    units: list[list[dict]] = []
    i = 0
    while i < len(messages):
        msg = messages[i]
        if msg.get("role") == "assistant" and msg.get("tool_calls"):
            unit = [msg]
            i += 1
            while i < len(messages) and messages[i].get("role") == "tool":
                unit.append(messages[i])
                i += 1
            units.append(unit)
        else:
            units.append([msg])
            i += 1
    return units


def _summarize_evicted(units: list[list[dict]], existing_summary: str = "") -> str:
    """Extract key facts from evicted conversation units into a concise rolling summary."""
    orders: list[str] = []
    tools_run: list[str] = []
    snippets: list[str] = []

    if existing_summary:
        for match in ORDER_ID_RE.findall(existing_summary):
            if match not in orders:
                orders.append(match)

    for unit in units:
        for msg in unit:
            role = msg.get("role")
            content = str(msg.get("content") or "")
            for match in ORDER_ID_RE.findall(content):
                if match not in orders:
                    orders.append(match)
            if role == "user" and not content.startswith("[Internal"):
                snippets.append(f"Customer asked: {content.splitlines()[0][:120]}")
            elif role == "assistant" and msg.get("tool_calls"):
                for call in msg["tool_calls"]:
                    name = call.get("function", {}).get("name")
                    if name and name not in tools_run:
                        tools_run.append(name)
            elif role == "assistant" and content:
                snippets.append(f"Assistant replied: {content[:120]}")

    parts = ["[Earlier conversation summary]"]
    if orders:
        parts.append(f"Orders discussed: {', '.join(orders[:10])}")
    if tools_run:
        parts.append(f"Tools already checked: {', '.join(tools_run[:12])}")
    if snippets:
        parts.append("Recent compacted points: " + " | ".join(snippets[-4:]))
    return "\n".join(parts)


@dataclass
class ContextManager:
    """Keeps model messages within a deterministic character/token budget."""

    max_chars: int = 28000
    keep_recent_units: int = 6
    summary: str = ""

    def fit_messages(self, messages: list[dict]) -> list[dict]:
        """Return a budgeted message list preserving system prompt and atomic recent units."""
        if not messages:
            return []

        system_msgs = [m for m in messages[:1] if m.get("role") == "system"]
        rest = messages[len(system_msgs):]
        units = _group_units(rest)

        def total_chars(candidate_units: list[list[dict]], summary_text: str) -> int:
            flat = list(system_msgs)
            if summary_text:
                flat.append({"role": "system", "content": summary_text})
            for u in candidate_units:
                flat.extend(u)
            return sum(
                len(str(m.get("content") or ""))
                + (len(json.dumps(m["tool_calls"], default=str)) if m.get("tool_calls") else 0)
                for m in flat
            )

        if len(units) <= self.keep_recent_units and total_chars(units, self.summary) <= self.max_chars:
            out = list(system_msgs)
            if self.summary:
                out.append({"role": "system", "content": self.summary})
            for u in units:
                out.extend(u)
            return out

        evicted: list[list[dict]] = []
        kept = list(units)
        while len(kept) > 1 and (
            len(kept) > self.keep_recent_units or total_chars(kept, self.summary) > self.max_chars
        ):
            evicted.append(kept.pop(0))

        if evicted:
            self.summary = _summarize_evicted(evicted, self.summary)

        out = list(system_msgs)
        if self.summary:
            out.append({"role": "system", "content": self.summary})
        for u in kept:
            out.extend(u)
        return out
