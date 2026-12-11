"""Runs the three agents in order for each customer message.

    customer message
        |
    TRIAGE (no tools)     what kind of problem is this?   off-topic -> polite refusal, stop
        |
    POLICY AGENT          searches policy, calls tools, drafts a reply
        |
    CHECKER (no tools)    code checks (+ a model review when the reply states shop policy)
        |   approved -> send the reply
        |   rejected -> the policy agent gets ONE chance to revise (checked again)
        |   rejected twice -> hand the case to a human with a ticket

Modes (the defaults, 'auto', are the fast ones):
    triage   'auto'  keyword rules first, the model only when the rules are unsure (0-1 calls)
             'model' always ask the model (1 call)
             'off'   no triage
    checker  'auto'  code checks always; the model review only when the reply relies on policy
                     passages, or makes a long answer without looking anything up (0-1 calls)
             'full'  code checks + model review every time (1 call)
             'code'  code checks only (0 calls)
             'off'   no checks

Why 'auto' matters on a local model: every prompt that is not the policy agent's own pushes the
policy agent's long prompt out of Ollama's cache, and re-reading it on a CPU takes a minute.
Turn.llm_calls tells you what a message really cost.

handle(text, on_event=...) streams progress to an observer (the web UI): 'stage' (which agent
is working), 'triage', the policy agent's thinking / tool_start / tool_end / llm_error, 'check'
and 'revise'.
"""

import inspect
import logging
from dataclasses import dataclass, field

from agent.checker import code_checks, review_with_model
from agent.llm import start_counting
from agent.policy_agent import PolicyAgent
from agent.triage import Triage, rule_triage, run_triage

OFF_TOPIC_REPLY = (
    "I can only help with your orders, deliveries, returns, refunds and our shop's "
    "policies. Is there something about an order I can help you with?"
)
TRIAGE_MODES = ("auto", "model", "off")
CHECKER_MODES = ("auto", "full", "code", "off")
MAX_HISTORY_STEPS = 40
log = logging.getLogger(__name__)


@dataclass
class Turn:
    reply: str
    triage: Triage
    trace: list = field(default_factory=list)  # every tool call, across all attempts
    verdicts: list = field(default_factory=list)  # what the checker said, in order
    stopped: str = "final"  # final | off_topic | max_steps | llm_error | checker_rejected
    llm_calls: int = 0
    revised: bool = False
    error: str | None = None  # why the model failed, for operators (not customers)


class SupportOrchestrator:
    def __init__(
        self,
        tools,
        llm,
        customer_email,
        checker="auto",
        triage="auto",
        max_steps=8,
        session_id=None,
        summary="",
        past_messages=None,
    ):
        """summary / past_messages restore a session after a restart: the rolling summary of
        the stored turns for the policy agent, and the customer's earlier messages for the
        checker (the last 10, as a live session keeps). Defaults: a new conversation."""
        if checker not in CHECKER_MODES:
            raise ValueError(f"checker must be one of {', '.join(CHECKER_MODES)}")
        if triage not in TRIAGE_MODES:
            raise ValueError(f"triage must be one of {', '.join(TRIAGE_MODES)}")
        self.llm = llm
        self.checker = checker
        self.triage_mode = triage
        self.email = customer_email.strip().lower()
        self.agent = PolicyAgent(
            tools, llm, self.email, max_steps=max_steps, session_id=session_id, summary=summary
        )
        # what earlier turns of this chat established: a follow-up reply may rely on it
        # ("yes, the 59.99 refund from before is complete")
        self.history = []
        self.past_messages = list(past_messages or [])[-10:]

    @staticmethod
    async def _emit(on_event, event):
        """Tell an observer what is happening. Never breaks the conversation."""
        if on_event is None:
            return
        try:
            outcome = on_event(event)
            if inspect.isawaitable(outcome):
                await outcome
        except Exception as exc:  # the conversation goes on (BR4.3)
            log.warning(
                "component=orchestrator event=observer_failed error=%s: %s",
                type(exc).__name__,
                exc,
            )

    async def _triage(self, user_text):
        if self.triage_mode == "off":
            return Triage(source="off")
        if self.triage_mode == "auto":
            found = rule_triage(user_text)
            if found:
                return found
        return await run_triage(self.llm, user_text)

    def _wants_model_review(self, reply, trace):
        if self.checker == "full":
            return True
        if self.checker != "auto":
            return False
        if any(step["tool"] == "search_policy" for step in trace):
            return True  # policy claims: code cannot check those
        return not trace and len(reply) > 160  # a long answer with nothing looked up

    async def _check(self, reply, user_text, trace, triage):
        evidence = self.history + trace
        said = "\n".join([*self.past_messages, user_text])
        problems = code_checks(reply, said, evidence, triage.intent, self.email)
        if problems:
            return {"stage": "code", "approved": False, "problems": problems}
        if self._wants_model_review(reply, trace):
            approved, found, usable = await review_with_model(self.llm, user_text, reply, evidence)
            return {"stage": "model", "approved": approved, "problems": found, "usable": usable}
        return {"stage": "code", "approved": True, "problems": []}

    def _remember(self, user_text, trace):
        self.past_messages = (self.past_messages + [user_text])[-10:]
        self.history = (self.history + list(trace))[-MAX_HISTORY_STEPS:]

    async def handle(self, user_text, on_event=None):
        counted = start_counting()  # only this message's calls, even when chats share one LLM

        def done(reply, stopped="final", trace=(), verdicts=(), revised=False, error=None):
            self._remember(user_text, trace)
            return Turn(
                reply, triage, list(trace), list(verdicts), stopped, counted[0], revised, error
            )

        if self.triage_mode != "off":
            await self._emit(on_event, {"type": "stage", "agent": "triage"})
        triage = await self._triage(user_text)
        if self.triage_mode != "off":
            await self._emit(
                on_event,
                {
                    "type": "triage",
                    "intent": triage.intent,
                    "order_id": triage.order_id,
                    "urgency": triage.urgency,
                    "summary": triage.summary,
                    "ok": triage.ok,
                    "source": triage.source,
                },
            )
        if triage.intent == "off_topic":
            return done(OFF_TOPIC_REPLY, "off_topic")

        await self._emit(on_event, {"type": "stage", "agent": "policy"})
        hint = triage.hint() if self.triage_mode != "off" and triage.ok else None
        result = await self.agent.ask(user_text, on_event=on_event, hint=hint)
        trace, verdicts, reply, revised = list(result.trace), [], result.reply, False
        if result.stopped != "final":  # the policy agent already handed over
            return done(result.reply, result.stopped, trace, error=result.error)
        if self.checker == "off":
            return done(reply, "final", trace)

        for attempt in (1, 2):
            await self._emit(on_event, {"type": "stage", "agent": "checker"})
            verdict = await self._check(reply, user_text, trace, triage)
            verdicts.append(verdict)
            await self._emit(on_event, {"type": "check", **verdict})
            if verdict["approved"]:
                return done(reply, "final", trace, verdicts, revised)
            if attempt == 2:
                break
            await self._emit(on_event, {"type": "revise", "problems": verdict["problems"]})
            await self._emit(on_event, {"type": "stage", "agent": "policy"})
            retry = await self.agent.revise(verdict["problems"], on_event=on_event)
            trace.extend(retry.trace)
            revised = True
            if retry.stopped != "final":
                return done(retry.reply, retry.stopped, trace, verdicts, revised, retry.error)
            reply = retry.reply

        self.agent._on_event = on_event  # so the UI sees the handover ticket being made
        try:
            handed = await self.agent._hand_over(
                "checker_rejected", 0, trace, "I want to make sure you get the right answer, so"
            )
        finally:
            self.agent._on_event = None
        return done(handed.reply, "checker_rejected", trace, verdicts, revised)
