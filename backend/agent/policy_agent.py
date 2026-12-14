"""The policy agent: reads a customer's message, uses the tools, writes the reply.

The loop:
    send the conversation + tool menu to the model
    model answers with text  -> that is the reply, done
    model asks for tools     -> we run them (through the MCP servers), add the results,
                                and ask the model again
It stops after max_steps rounds. If it gets stuck, or the model is unreachable, the harness
creates an escalation for a human itself, so the customer is never left hanging.

It can be used alone, or inside the SupportOrchestrator (agent/orchestrator.py), which adds a
triage step before it (ask(..., hint=...)) and a checker after it (revise(problems)).
"""

import inspect
import json
import logging
import os
import re
import time
import uuid
from dataclasses import dataclass, field

from agent.context_manager import ContextManager, budget_from_env, truncate_tool_result
from agent.llm import LLMError
from agent.prompts import POLICY_AGENT_PROMPT

log = logging.getLogger(__name__)


@dataclass
class AgentResult:
    reply: str
    trace: list = field(default_factory=list)  # every tool call: name, arguments, result
    steps: int = 0  # how many times the model was called
    stopped: str = "final"  # final | max_steps | llm_error
    error: str | None = None  # why the model failed, for operators (not customers)


def _strip_thinking(text):
    """Some local models print <think>...</think>. The customer must not see that."""
    return re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()


def _assistant_dict(message):
    """The model's message in a form we can send back. Keeps provider extras on tool calls
    (Gemini needs its 'thought signature' sent back unchanged)."""
    out = {"role": "assistant", "content": message.content or ""}
    calls = []
    for call in message.tool_calls or []:
        item = {
            "id": call.id,
            "type": "function",
            "function": {"name": call.function.name, "arguments": call.function.arguments or "{}"},
        }
        extra = getattr(call, "extra_content", None)
        if extra:
            item["extra_content"] = extra
        calls.append(item)
    if calls:
        out["tool_calls"] = calls
    return out


class PolicyAgent:
    def __init__(self, tools, llm, customer_email, max_steps=8, session_id=None, summary=""):
        """summary: what earlier turns established (text or SummaryFacts), e.g. after a
        session was restored from its stored turns; it seeds the rolling summary."""
        self.tools = tools
        self.llm = llm
        self.customer_email = customer_email.strip().lower()
        self.max_steps = max_steps
        self.session_id = session_id or uuid.uuid4().hex
        self.tool_menu = tools.openai_tools()
        self.messages = [{"role": "system", "content": POLICY_AGENT_PROMPT}]
        self.context_manager = ContextManager(
            max_chars=budget_from_env(),
            keep_recent_units=int(os.getenv("KEEP_RECENT_MESSAGES", "8")),
            summary=summary,
        )
        self._on_event = None
        self.last_user_text = ""

    def _add(self, message):
        """Append to the history, then keep it within the 50-message bound (BR1.1)."""
        self.messages.append(message)
        self.context_manager.trim_history(self.messages)

    async def _emit(self, event):
        """Tell an observer (the web UI) what is happening. Never breaks the agent."""
        if self._on_event is None:
            return
        try:
            outcome = self._on_event(event)
            if inspect.isawaitable(outcome):
                await outcome
        except Exception as exc:  # the turn goes on to its reply (BR4.3)
            log.warning(
                "component=policy_agent event=observer_failed error=%s: %s",
                type(exc).__name__,
                exc,
            )

    async def _call_tool(self, name, sent, trace, call_id=None):
        server = getattr(self.tools, "server_of", {}).get(name)
        await self._emit(
            {"type": "tool_start", "id": call_id, "tool": name, "server": server, "arguments": sent}
        )
        started = time.perf_counter()
        result = await self.tools.call(name, sent)
        elapsed = round((time.perf_counter() - started) * 1000)
        trace.append({"tool": name, "arguments": sent, "result": result})
        await self._emit(
            {
                "type": "tool_end",
                "id": call_id,
                "tool": name,
                "server": server,
                "arguments": sent,
                "result": result,
                "elapsed_ms": elapsed,
            }
        )
        return result

    async def _run_tool(self, call, trace):
        name = call.function.name
        try:
            args = json.loads(call.function.arguments or "{}")
            if not isinstance(args, dict):
                raise ValueError("arguments must be a JSON object")
        except ValueError as exc:
            result = {
                "success": False,
                "code": "BAD_ARGUMENTS",
                "message": f"Could not read the tool arguments: {exc}",
            }
            trace.append({"tool": name, "arguments": call.function.arguments, "result": result})
            await self._emit(
                {
                    "type": "tool_end",
                    "id": call.id,
                    "tool": name,
                    "server": None,
                    "arguments": call.function.arguments,
                    "result": result,
                    "elapsed_ms": 0,
                }
            )
            return result
        sent = self.tools.prepare_args(name, args, self.session_id, self.customer_email)
        return await self._call_tool(name, sent, trace, call.id)

    async def _escalate(self, reason, trace):
        """Harness-level safety net: hand the case to a human without relying on the model."""
        summary = (
            f"Automatic handover ({reason}). Customer's last message: {self.last_user_text[:600]}"
        )
        sent = self.tools.prepare_args(
            "create_escalation",
            {"summary": summary, "priority": "normal"},
            self.session_id,
            self.customer_email,
        )
        return await self._call_tool("create_escalation", sent, trace, "handover")

    async def ask(self, user_text, on_event=None, hint=None):
        """One customer message in, one reply out. Conversation history is kept between calls.

        on_event (optional, sync or async) receives progress events as dicts:
        thinking, tool_start, tool_end, llm_error. The web UI uses them to show the work live.
        hint: an optional note from the triage step (may be wrong; the agent must verify).
        """
        self.last_user_text = user_text
        content = user_text
        if hint:
            content = (
                f"{user_text}\n\n---\n[Internal note from the triage step, not written by "
                f"the customer. It may be wrong, verify with tools.]\n{hint}"
            )
        self._add({"role": "user", "content": content})
        return await self._run(on_event)

    async def revise(self, problems, on_event=None):
        """The checker rejected the last draft: ask for a corrected reply (tools may run again)."""
        listed = "\n".join(f"- {p}" for p in problems)
        self._add(
            {
                "role": "user",
                "content": (
                    "[Internal review, not from the customer] Your draft reply was rejected:\n"
                    f"{listed}\nWrite a corrected reply for the customer. "
                    "Use tools again if you need facts. "
                    "State only what tool results or retrieved policy passages support. "
                    "Do not mention this review."
                ),
            }
        )
        return await self._run(on_event)

    async def _run(self, on_event):
        self._on_event = on_event
        try:
            return await self._loop()
        finally:
            self._on_event = None

    async def _loop(self):
        trace = []
        retried_empty = False
        for step in range(1, self.max_steps + 1):
            await self._emit({"type": "thinking", "step": step})
            try:
                budgeted = self.context_manager.fit_messages(self.messages)
                message = await _in_thread(self.llm.complete, budgeted, self.tool_menu)
            except LLMError as err:
                await self._emit({"type": "llm_error", "message": str(err)})
                return await self._hand_over(
                    "llm_error", step - 1, trace, "I'm having trouble right now, so", str(err)
                )
            self._add(_assistant_dict(message))
            calls = message.tool_calls or []
            if not calls:
                reply = _strip_thinking(message.content)
                if not reply and not retried_empty:
                    # local models occasionally return nothing at all: ask once more
                    retried_empty = True
                    self.messages.pop()
                    continue
                if not reply:
                    reply = (
                        "Sorry, I couldn't put an answer together. Could you rephrase your "
                        "question, or ask me to pass this to our support team?"
                    )
                    self.messages[-1]["content"] = reply
                return AgentResult(reply, trace, step, "final")
            for call in calls:
                result = await self._run_tool(call, trace)
                text = truncate_tool_result(json.dumps(result, default=str))
                self._add({"role": "tool", "tool_call_id": call.id, "content": text})
        return await self._hand_over(
            "max_steps", self.max_steps, trace, "I wasn't able to finish this myself, so"
        )

    async def _hand_over(self, reason, steps, trace, lead_in, error=None):
        ticket = await self._escalate(reason, trace)
        if ticket.get("success"):
            reply = (
                f"{lead_in} I've passed your case to our support team. "
                f"Your ticket number is {ticket['escalation_id']}."
            )
        else:
            reply = f"{lead_in} please contact our support team directly."
        self._add({"role": "assistant", "content": reply})
        return AgentResult(reply, trace, steps, reason, error)


async def _in_thread(fn, *args):
    import asyncio

    return await asyncio.to_thread(fn, *args)
