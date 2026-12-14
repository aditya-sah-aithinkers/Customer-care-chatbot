"""The triage agent: reads the customer's message and decides what kind of problem it is.

It has NO tools. It only classifies, which makes it cheap and safe. Its answer is a hint for
the policy agent, never a command.

Two ways to classify:
  rule_triage(text)        plain keyword rules, instant, no model call. Handles the clear cases
                           ("return order E1001", "where is my parcel", "cancel my order", "hi").
  run_triage(llm, text)    one model call, for what the rules cannot tell (off-topic requests,
                           unusual wording).
  triage(llm, text)        the rules first, the model only if the rules give up.

Skipping the model matters on a local model: every extra prompt costs time, and a different
prompt also pushes the policy agent's long prompt out of Ollama's cache.

The model's answer is validated before anyone uses it:
  - an unknown intent becomes 'other'
  - an order number the customer never wrote is thrown away (models make them up)
  - if the model's reply is not usable JSON, we fall back to 'other' and carry on
"""

import asyncio
import re
from dataclasses import dataclass

from agent.llm import LLMError
from agent.prompts import TRIAGE_PROMPT
from agent.util import parse_json_object

INTENTS = (
    "refund_request",
    "cancel_order",
    "delivery_issue",
    "order_status",
    "policy_question",
    "human_request",
    "off_topic",
    "other",
)


@dataclass
class Triage:
    intent: str = "other"
    order_id: str | None = None
    urgency: str = "normal"
    summary: str = ""
    ok: bool = True  # False when the model's answer could not be used
    source: str = "model"  # "rules" or "model"

    def hint(self):
        text = (
            f"intent={self.intent}; order number the customer wrote: "
            f"{self.order_id or 'none'}; urgency={self.urgency}"
        )
        return f"{text}; summary: {self.summary}" if self.summary else text


# ------------------------------------------------------------------ rules ---

# E1001-style order numbers (and the long test ids like T7f5fe8...): a letter or two, then a
# digit, then more letters/digits. Tracking numbers like TRK777... do not match.
ORDER_ID_RE = re.compile(r"(?<![A-Za-z0-9])([A-Za-z]{1,2}\d[0-9A-Za-z]{2,40})(?![A-Za-z0-9])")


def _words(*patterns):
    return re.compile(r"\b(?:" + "|".join(patterns) + r")\b")


URGENT = _words(r"fraud\w*", "scam", "chargeback", "lawyer", "legal", "sue", "court", "police")
GREETING = re.compile(
    r"^\s*(?:hi|hello|hey|thanks?|thank you|thx|ok|okay|bye|good (?:morning|evening))"
    r"(?:\s+there)?[\s!.]*$"
)
HUMAN = _words(
    "human",
    "real person",
    "speak (?:to|with)",
    "talk (?:to|with)",
    "manager",
    "supervisor",
    r"complain\w*",
)
CANCEL = _words(r"cancel\w*")
REFUND = _words(
    r"refund\w*",
    r"return\w*",
    "money back",
    "send (?:it|them|this) back",
    "exchange",
    "does ?n'?t fit",
    "does not fit",
    "too (?:small|big|large|tight|loose)",
    "wrong (?:size|item|colou?r)",
    "faulty",
    "broken",
    "defective",
)
DELIVERY = _words(
    r"where(?:'s| is| are)",
    r"track\w*",
    "parcel",
    "package",
    r"deliver\w*",
    "shipping",
    "shipment",
    "shipped",
    r"arriv\w*",
    "lost",
    "missing",
    "damaged",
    "late",
    "delayed",
)
STATUS = _words("order", "status")
QUESTION = re.compile(r"^\s*(?:how|what|what's|can|do|does|is|are|which|when)\b|\?\s*$")
POLICY_TOPIC = _words(
    "polic(?:y|ies)",
    r"return\w*",
    r"refund\w*",
    r"ship\w*",
    r"deliver\w*",
    "store credit",
    r"gift cards?",
    "final[- ]sale",
    "clearance",
    r"cancel\w*",
    "fees?",
    "rules?",
    "window",
)
PERSONAL = _words("my", "mine", "i want", "i'd like", "please")  # about the customer's own order


def rule_triage(user_text):
    """Classify the clear cases with keyword rules. Returns a Triage, or None if unsure."""
    text = (user_text or "").replace("\u2019", "'").replace("\u2018", "'").lower()
    found = ORDER_ID_RE.search(user_text or "")
    order_id = found.group(1) if found else None
    urgency = "high" if URGENT.search(text) else "normal"

    def result(intent):
        return Triage(intent, order_id, urgency, "", True, "rules")

    if GREETING.match(text):
        return result("other")
    if HUMAN.search(text):
        return result("human_request")
    if (
        not order_id
        and QUESTION.search(text)
        and POLICY_TOPIC.search(text)
        and not PERSONAL.search(text)
    ):
        return result("policy_question")
    if CANCEL.search(text):
        return result("cancel_order")
    if REFUND.search(text):
        return result("refund_request")
    if DELIVERY.search(text):
        return result("delivery_issue")
    if order_id and STATUS.search(text):
        return result("order_status")
    return None


async def triage(llm, user_text):
    """The rules first (free and instant); the model only when the rules are unsure."""
    return rule_triage(user_text) or await run_triage(llm, user_text)


# ------------------------------------------------------------------ model ---


async def run_triage(llm, user_text):
    messages = [
        {"role": "system", "content": TRIAGE_PROMPT},
        {"role": "user", "content": user_text},
    ]
    try:
        reply = await asyncio.to_thread(llm.complete, messages, None, 0)
    except LLMError:
        return Triage(ok=False)
    data = parse_json_object(reply.content)
    if data is None:
        return Triage(ok=False)

    intent = str(data.get("intent", "other")).strip().lower()
    if intent not in INTENTS:
        intent = "other"
    order_id = data.get("order_id")
    if not isinstance(order_id, str) or not order_id.strip():
        order_id = None
    else:
        # keep it only if the customer really wrote it, spelled the way they wrote it
        # (order ids are not always upper case, e.g. test orders like T7f5fe8...)
        found = re.search(
            rf"(?<![A-Za-z0-9]){re.escape(order_id.strip())}(?![A-Za-z0-9])", user_text, re.I
        )
        order_id = found.group(0) if found else None
    urgency = "high" if str(data.get("urgency", "")).strip().lower() == "high" else "normal"
    return Triage(intent, order_id, urgency, str(data.get("summary", ""))[:200], True)
