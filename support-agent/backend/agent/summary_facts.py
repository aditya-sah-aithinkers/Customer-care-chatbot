"""The facts a rolling summary keeps when older turns leave the agent's history (FR6.2).

Structured tool results come first (refunds, store credit, tickets: order, amount, outcome,
id), then what plain text says (order IDs, money amounts, ticket references), then short
notes. render() caps the text: notes go first, then plain order IDs and amounts, then an
earlier summary carried in as text, and only then the oldest refund, credit and ticket facts,
with a count of what was left out (BR2.1, BR2.2).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

HEADER = "[Earlier conversation summary]"
SUMMARY_CAP = 2000
MAX_NOTES = 8
ORDER_ID_RE = re.compile(r"\bE\d{4,}\b")
AMOUNT_RE = re.compile(r"(?<![\w.])(?:\$|₹|€|£)?\s?(\d+\.\d{2})(?![\w])")
TICKET_RE = re.compile(
    r"\b(?:ticket|escalation)\s*(?:number|no\.?|id)?\s*(?:is|:)?\s*#?\s*(\d+)|\bT-(\d+)\b", re.I
)
REFUND_TOOLS = ("issue_refund", "get_refund_status")
TICKET_TOOLS = ("create_escalation", "get_ticket_status")


def _money(value) -> str:
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return str(value)


def _args(call: dict) -> dict:
    try:
        parsed = json.loads(call.get("function", {}).get("arguments") or "{}")
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


@dataclass
class SummaryFacts:
    """Ordered, de-duplicated facts. `base` is an earlier summary handed in as plain text."""

    base: str = ""
    events: dict[tuple, str] = field(default_factory=dict)  # (kind, id) -> line, oldest first
    plain: list[tuple[str, str]] = field(default_factory=list)  # (orders|amounts|tools, value)
    notes: list[str] = field(default_factory=list)

    def is_empty(self) -> bool:
        return not (self.base or self.events or self.plain or self.notes)

    # ---------------------------------------------------------------- folding
    def _add_plain(self, kind: str, value: str) -> None:
        if (kind, value) not in self.plain:
            self.plain.append((kind, value))

    def _add_event(self, key: tuple, line: str) -> None:
        self.events[key] = line  # a later status replaces the line, the position stays

    def _note(self, text: str) -> None:
        self.notes = (self.notes + [text])[-MAX_NOTES:]

    def fold_text(self, text: str) -> None:
        for order_id in ORDER_ID_RE.findall(text):
            self._add_plain("orders", order_id)
        for amount in AMOUNT_RE.findall(text):
            self._add_plain("amounts", amount)
        for match in TICKET_RE.finditer(text):
            ticket = match.group(1) or match.group(2)
            if ("ticket", ticket) not in self.events:
                self._add_event(("ticket", ticket), f"Ticket {ticket}")

    def fold_tool_result(self, name: str, args: dict, content: str) -> None:
        try:
            result = json.loads(content)
        except ValueError:
            result = None
        if not isinstance(result, dict):  # cut or not JSON: read it as text
            self.fold_text(content)
            return
        order_id = result.get("order_id") or args.get("order_id")
        if order_id:
            self._add_plain("orders", str(order_id))
        if name in REFUND_TOOLS or name == "issue_store_credit":
            self._fold_money(name, args, result, order_id)
        elif name in TICKET_TOOLS:
            self._fold_ticket(args, result, order_id)

    def _fold_money(self, name, args, result, order_id) -> None:
        credit = name == "issue_store_credit"
        label = "Store credit" if credit else "Refund"
        if not result.get("success"):
            amount = _money(args.get("amount"))
            line = f"{label}: order {order_id}, {amount}, failed: {result.get('code')}"
            self._add_event((label, order_id, amount, "failed"), line)
            return
        if credit:
            ident = result.get("credit_id")
            amount = _money(result.get("credit", args.get("amount")))
            line = f"Store credit: order {order_id}, {amount}, issued (credit {ident})"
        else:
            ident = result.get("refund_id")
            amount = _money(result.get("refunded", args.get("amount")))
            line = f"Refund: order {order_id}, {amount}, {result.get('status')} (refund {ident})"
        self._add_event((label, ident), line)

    def _fold_ticket(self, args, result, order_id) -> None:
        ticket = result.get("escalation_id") or args.get("escalation_id")
        if not result.get("success") or ticket is None:
            return
        where = f" (order {order_id})" if order_id else ""
        self._add_event(("ticket", str(ticket)), f"Ticket {ticket}: {result.get('status')}{where}")

    def fold_units(self, units: list[list[dict]]) -> None:
        """Fold evicted history units (a tool-call message travels with its results)."""
        for unit in units:
            calls = {}
            for msg in unit:
                role, content = msg.get("role"), str(msg.get("content") or "")
                if role == "user":
                    if content.startswith("[Internal"):
                        continue
                    self.fold_text(content.split("\n\n---\n[Internal")[0])
                    self._note(f"Customer asked: {content.splitlines()[0][:120]}")
                elif role == "assistant" and msg.get("tool_calls"):
                    for call in msg["tool_calls"]:
                        name = call.get("function", {}).get("name")
                        calls[call.get("id")] = (name, _args(call))
                        if name:
                            self._add_plain("tools", name)
                elif role == "assistant" and content:
                    self.fold_text(content)
                    self._note(f"Assistant replied: {content[:120]}")
                elif role == "tool":
                    name, args = calls.get(msg.get("tool_call_id"), (None, {}))
                    self.fold_tool_result(name, args, content)

    def fold_turns(self, turns: list[dict]) -> None:
        """Fold stored chat turns (text only: chat_turns holds no tool results), in order."""
        units = []
        for turn in turns:
            units.append([{"role": "user", "content": turn.get("user_message") or ""}])
            units.append([{"role": "assistant", "content": turn.get("assistant_reply") or ""}])
        self.fold_units(units)

    # ---------------------------------------------------------------- rendering
    @staticmethod
    def _compose(notes, plain, base, events, omitted) -> str:
        def listed(kind, label):
            values = [v for k, v in plain if k == kind]
            return [f"{label}: {', '.join(values)}"] if values else []

        lines = [HEADER]
        lines += [line for line in base.splitlines() if line.strip() and line != HEADER]
        lines += listed("orders", "Orders discussed") + events
        lines += listed("amounts", "Amounts mentioned") + listed("tools", "Tools already checked")
        if notes:
            lines.append("Notes: " + " | ".join(notes))
        if omitted:
            lines.append(f"({omitted} earlier facts omitted)")
        return "\n".join(lines)

    def render(self, cap: int = SUMMARY_CAP) -> str:
        """The summary text, at most `cap` characters; empty when nothing was folded."""
        if self.is_empty():
            return ""
        notes, plain, base = list(self.notes), list(self.plain), self.base
        events, omitted = list(self.events.values()), 0
        text = self._compose(notes, plain, base, events, omitted)
        while len(text) > cap:
            if notes:
                notes.pop(0)
            elif plain:
                plain.pop(0)
                omitted += 1
            elif base:
                omitted += max(1, len(base.splitlines()) - 1)
                base = ""
            elif len(events) > 1:
                events.pop(0)
                omitted += 1
            elif events and len(events[0]) > 3:  # one fact alone is too long: shorten it
                over = len(text) - cap
                events[0] = events[0][: max(0, len(events[0]) - over - 3)] + "..."
            else:
                return text[:cap]
            text = self._compose(notes, plain, base, events, omitted)
        return text
