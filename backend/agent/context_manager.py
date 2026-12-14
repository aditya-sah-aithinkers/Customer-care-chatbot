"""Runtime context-window management for multi-turn agent conversations.

Keeps every model payload and the agent's own history bounded (FR6.1, NFR6):
1. A tool result is cut at 4,000 characters with a visible marker (BR1.2).
2. The history holds at most 50 messages besides the system prompt (BR1.1).
3. Every payload stays within the character budget (BR1.3, default 28,000).
Messages are moved in atomic units, so an assistant tool-call message always stays with its
tool results (the OpenAI/Gemini pairing rule). What leaves the history is folded into a
fact-keeping rolling summary (agent/summary_facts.py) instead of being dropped (FR6.2).
"""

from __future__ import annotations

import json
import logging
import os

from agent.summary_facts import SummaryFacts

__all__ = ["ContextManager", "SummaryFacts", "budget_from_env", "truncate_tool_result"]

log = logging.getLogger(__name__)

TOOL_RESULT_LIMIT = 4000
SHRUNK_RESULT_LIMIT = 200
OMITTED_RESULT = "[result omitted to fit the context budget]"
DEFAULT_BUDGET = 28000
MIN_BUDGET = 8000
MAX_MESSAGES = 50


class ContextConfigError(ValueError):
    """MAX_CONTEXT_CHARS is not a usable budget."""


def budget_from_env(environ=None) -> int:
    """MAX_CONTEXT_CHARS (default 28,000); below 8,000 is refused (NFR6.11)."""
    raw = (environ if environ is not None else os.environ).get("MAX_CONTEXT_CHARS")
    if raw is None or not str(raw).strip():
        return DEFAULT_BUDGET
    try:
        value = int(raw)
    except ValueError:
        raise ContextConfigError(
            f"MAX_CONTEXT_CHARS={raw!r} is not a whole number of characters"
        ) from None
    if value < MIN_BUDGET:
        raise ContextConfigError(
            f"MAX_CONTEXT_CHARS={value} is too small: the minimum is {MIN_BUDGET} characters, "
            "so the system prompt and a full summary still leave room for a turn"
        )
    return value


def truncate_tool_result(text: str, limit: int = TOOL_RESULT_LIMIT) -> str:
    """Keep the first `limit` characters and say how many were cut (BR1.2)."""
    if len(text) <= limit:
        return text
    return f"{text[:limit]}[truncated: {len(text) - limit} more characters]"


def _chars(messages: list[dict]) -> int:
    return sum(
        len(str(m.get("content") or ""))
        + (len(json.dumps(m["tool_calls"], default=str)) if m.get("tool_calls") else 0)
        for m in messages
    )


def estimate_tokens(messages: list[dict]) -> int:
    """Rough ~4-chars-per-token estimate across serialized message content."""
    return max(1, _chars(messages) // 4)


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


def _shrink_unit(unit: list[dict], fits) -> list[dict]:
    """Cut a unit's tool results to 200 characters, then omit the oldest until it fits."""
    shrunk = [
        {**m, "content": truncate_tool_result(str(m.get("content") or ""), SHRUNK_RESULT_LIMIT)}
        if m.get("role") == "tool"
        else m
        for m in unit
    ]
    for i, msg in enumerate(shrunk):
        if fits(shrunk):
            break
        if msg.get("role") == "tool":
            shrunk[i] = {**msg, "content": OMITTED_RESULT}
    return shrunk


class ContextManager:
    """Keeps model messages within a deterministic character budget and message bound."""

    def __init__(
        self,
        max_chars: int = DEFAULT_BUDGET,
        keep_recent_units: int = 6,
        summary: str | SummaryFacts = "",
        max_messages: int = MAX_MESSAGES,
    ):
        self.max_chars = max_chars
        self.keep_recent_units = keep_recent_units
        self.max_messages = max_messages
        self.facts = summary if isinstance(summary, SummaryFacts) else SummaryFacts(base=summary)

    @property
    def summary(self) -> str:
        return self.facts.render()

    def _split(self, messages: list[dict]) -> tuple[list[dict], list[list[dict]]]:
        system = [m for m in messages[:1] if m.get("role") == "system"]
        return system, _group_units(messages[len(system) :])

    def _evicted(self, messages, system, units, evicted) -> None:
        """Units already folded into the facts leave the history too; log the pressure."""
        if not evicted:
            return
        messages[:] = system + [m for unit in units for m in unit]
        log.debug(
            "component=context event=evicted units=%d summary_chars=%d",
            len(evicted),
            len(self.summary),
        )

    def _payload(self, system, units) -> list[dict]:
        out = list(system)
        summary = self.summary
        if summary:
            out.append({"role": "system", "content": summary})
        for unit in units:
            out.extend(unit)
        return out

    def trim_history(self, messages: list[dict]) -> list[dict]:
        """Evict the oldest whole units until at most max_messages remain (BR1.1)."""
        system, units = self._split(messages)
        evicted = []
        while len(units) > 1 and sum(len(u) for u in units) > self.max_messages:
            evicted.append(units.pop(0))
        self.facts.fold_units(evicted)
        self._evicted(messages, system, units, evicted)
        return messages

    def fit_messages(self, messages: list[dict]) -> list[dict]:
        """Return a payload within max_chars; evicted units also leave `messages` (BR1.3)."""
        if not messages:
            return []
        system, units = self._split(messages)
        evicted = []
        while len(units) > 1 and (
            len(units) > self.keep_recent_units
            or _chars(self._payload(system, units)) > self.max_chars
        ):
            evicted.append(units.pop(0))
            self.facts.fold_units(evicted[-1:])  # one at a time: the summary is measured too
        self._evicted(messages, system, units, evicted)
        payload = self._payload(system, units)
        if units and _chars(payload) > self.max_chars:
            head = self._payload(system, [])
            newest = _shrink_unit(units[-1], lambda u: _chars(head + u) <= self.max_chars)
            payload = head + newest
        return payload
