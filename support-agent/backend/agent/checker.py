"""The checker agent: reviews the policy agent's DRAFT reply before the customer sees it.

It has NO tools and cannot move money: it can only read evidence and say yes or no.
Two layers, because each catches what the other misses:

  1. code_checks (plain code, no model): amounts, order numbers and ticket numbers in the
     reply must appear in the tool results or the customer's message; "your refund is done"
     needs a tool that really completed it; a pending refund must not be called complete;
     other people's email addresses must not appear. A model cannot argue with these.
  2. review_with_model (one model call): is every policy claim supported by the policy
     passages the assistant actually retrieved? Any invented rule, promise or leak?

These checks are deliberately conservative: when in doubt they reject, and the policy agent
gets one chance to fix the reply before the case is handed to a human.
"""

import asyncio
import json
import re
from decimal import Decimal, InvalidOperation

from agent.llm import LLMError
from agent.prompts import CHECKER_PROMPT
from agent.util import parse_json_object

MONEY_RE = re.compile(
    r"(?<![\w.])(?:\$|₹|€|£)?\s?(\d{1,3}(?:,\d{3})+\.\d{2}|\d+\.\d{2})(?![\w])"
    r"|\$\s?(\d+)(?![\w.])"
)
ORDER_RE = re.compile(r"(?<![A-Za-z0-9])([A-Za-z]\d{3,6})(?![A-Za-z0-9])")
TICKET_RE = re.compile(r"\bticket\s*(?:number|no\.?|id)?\s*(?:is|:)?\s*#?\s*(\d+)", re.I)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")  # ends on a letter: no trailing full stop
# text between two words of a sentence: anything except a sentence end
# ("59.99" is not a sentence end)
GAP = r"(?:[^.!?]|(?<=\d)\.(?=\d)){0,60}"
REFUND_DONE_RE = re.compile(
    r"\byour\s+(?:refund|money)\b" + GAP + r"\b(?:has|have|was|is)\s+"
    r"(?:now\s+|already\s+|been\s+|successfully\s+|fully\s+)*"
    r"(?:refunded|complete|completed|processed|issued|sent)\b"
    r"|\bi(?:'ve|\s+have)\s+(?:now\s+)?(?:successfully\s+)?(?:refunded|issued\s+(?:a\s+|your\s+)?refund)\b"
    r"|\bwe(?:'ve|\s+have)\s+(?:now\s+)?refunded\b",
    re.I,
)
CANCEL_DONE_RE = re.compile(
    r"\byour\s+order\b"
    + GAP
    + r"\b(?:has|have|was|is)\s+(?:now\s+|already\s+|been\s+|successfully\s+)*"
    r"(?:cancelled|canceled)\b"
    r"|\bi(?:'ve|\s+have)\s+(?:now\s+)?(?:successfully\s+)?(?:cancelled|canceled)\b",
    re.I,
)


def _amounts(text):
    found = set()
    for match in MONEY_RE.finditer(text or ""):
        raw = (match.group(1) or match.group(2) or "").replace(",", "")
        try:
            found.add(Decimal(raw).quantize(Decimal("0.01")))
        except InvalidOperation:
            pass
    return found


def _tool_text(trace):
    return json.dumps([step["result"] for step in trace], default=str)


def _succeeded(trace, tool, **required):
    for step in trace:
        result = step["result"]
        if (
            step["tool"] == tool
            and result.get("success")
            and all(result.get(k) == v for k, v in required.items())
        ):
            return True
    return False


MONEY_WORDS_RE = re.compile(r"\b(?:store\s+credit|refunds?)\b", re.I)
OFFER_WORDS_RE = re.compile(
    r"\b(?:offer|would you like|we can|i can|can give|can issue|instead|"
    r"happy to)\b",
    re.I,
)
REFUSAL_WORDS_RE = re.compile(
    r"\b(?:can'?t|cannot|can not|not|no|unable|nothing|already)\b|n't\b", re.I
)


def _remaining_refundable(trace):
    """The latest remaining_refundable any tool reported, or None."""
    for step in reversed(trace):
        value = step["result"].get("remaining_refundable")
        if value is not None:
            try:
                return Decimal(str(value))
            except InvalidOperation:
                return None
    return None


def _offers_money(reply):
    """Sentences that OFFER a refund or store credit (not ones that say it is not possible)."""
    sentences = re.split(r"(?<=[.!?])\s+", (reply or "").replace("’", "'"))
    return [
        s
        for s in sentences
        if MONEY_WORDS_RE.search(s) and OFFER_WORDS_RE.search(s) and not REFUSAL_WORDS_RE.search(s)
    ]


def _refund_states(trace):
    """Every refund status a tool showed: refunds made now, and earlier ones (an order that was
    refunded last week is listed by get_order_status, so 'it was already refunded' is backed)."""
    states = set()
    for step in trace:
        result = step["result"]
        if not result.get("success"):
            continue
        if step["tool"] in ("issue_refund", "cancel_order", "get_refund_status") and result.get(
            "status"
        ):
            states.add(result["status"])
        for past in result.get("refunds") or []:
            if isinstance(past, dict) and past.get("status"):
                states.add(past["status"])
    return states


def code_checks(reply, user_text, trace, intent=None, customer_email=None):
    """Return a list of problems found by plain code. Empty list means nothing wrong."""
    problems = []
    evidence = _tool_text(trace)

    allowed_amounts = _amounts(evidence) | _amounts(user_text)
    for amount in sorted(_amounts(reply) - allowed_amounts):
        problems.append(
            f"The reply mentions the amount {amount} but no tool result or customer "
            f"message contains it."
        )

    known_orders = {o.upper() for o in ORDER_RE.findall(evidence)} | {
        o.upper() for o in ORDER_RE.findall(user_text)
    }
    for order in sorted({o.upper() for o in ORDER_RE.findall(reply)} - known_orders):
        problems.append(
            f"The reply mentions order {order}, which is not in any tool result or "
            f"the customer's message."
        )

    tickets = {
        str(step["result"].get("escalation_id"))
        for step in trace
        if step["tool"] == "create_escalation" and step["result"].get("success")
    }
    for number in sorted(set(TICKET_RE.findall(reply)) - tickets):
        problems.append(
            f"The reply mentions ticket {number}, but no ticket with that number was created."
        )

    if REFUND_DONE_RE.search(reply):
        states = _refund_states(trace)
        if "completed" in states:
            pass
        elif "pending" in states:
            problems.append(
                "The reply says the refund is complete, but the tool says it is still pending."
            )
        else:
            problems.append(
                "The reply says a refund was made, but no refund tool reported success."
            )
    if CANCEL_DONE_RE.search(reply) and not (
        _succeeded(trace, "cancel_order", cancelled=True)
        or _succeeded(trace, "get_order_status", status="cancelled")
    ):  # cancelled earlier
        problems.append(
            "The reply says an order was cancelled, but cancel_order did not report success."
        )

    remaining = _remaining_refundable(trace)
    if remaining is not None and remaining <= 0 and _offers_money(reply):
        problems.append(
            "The reply offers a refund or store credit, but the tools say nothing is left "
            "to refund on this order (remaining_refundable 0.00). Store credit comes out "
            "of the same amount."
        )

    if intent == "policy_question" and not _succeeded(trace, "search_policy"):
        problems.append(
            "This was a policy question, but the assistant never searched the policy documents."
        )

    if customer_email:
        for email in {e.lower() for e in EMAIL_RE.findall(reply)} - {customer_email.lower()}:
            problems.append(
                f"The reply contains an email address ({email}) that is not the customer's."
            )
    return problems


def build_evidence(trace, limit=6000):
    """What the model reviewer gets to see: retrieved policy passages and tool results.
    If it is too long, the OLDEST steps are dropped first (the newest ones back the draft)."""
    passages, calls = [], []
    budget = limit - 120
    for step in reversed(trace):
        result, name = step["result"], step["tool"]
        if name == "search_policy" and result.get("success"):
            found = [
                f"[{hit['source']} > {hit['heading']}] {hit['text']}"
                for hit in result.get("results", [])
            ]
            found = [p for p in found if p not in passages]
            line = f"search_policy -> confident={result.get('confident')}"
        else:
            args = {
                k: v
                for k, v in (
                    step["arguments"] if isinstance(step["arguments"], dict) else {}
                ).items()
                if k not in ("customer_email", "idempotency_key")
            }
            found = []
            result_text = json.dumps(result, default=str)[:600]
            line = f"{name}({json.dumps(args, default=str)}) -> {result_text}"
        cost = sum(len(p) + 1 for p in found) + len(line) + 1
        if cost > budget:
            break
        budget -= cost
        passages[:0] = found
        calls.insert(0, line)
    text = (
        "POLICY PASSAGES:\n"
        + ("\n".join(passages) or "(none retrieved)")
        + "\n\nTOOL CALLS AND RESULTS:\n"
        + ("\n".join(calls) or "(no tools were called)")
    )
    return text[:limit]


def _normal(text):
    text = (text or "").replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", text).strip().lower()


def verified_problems(problems, draft):
    """Keep only problems that quote words really found in the draft.

    Small models often 'reject' by copying the rule list from their instructions, which says
    nothing about this draft. A rejection must point at an actual sentence, so we can trust it."""
    kept, plain_draft = [], _normal(draft)
    for problem in problems if isinstance(problems, list) else []:
        if not isinstance(problem, dict):
            continue
        quote, issue = (
            _normal(str(problem.get("quote", ""))).strip(" .\"'"),
            str(problem.get("issue", "")).strip(),
        )
        if len(quote) >= 6 and quote in plain_draft and issue:
            kept.append(f'"{str(problem["quote"]).strip()[:150]}": {issue[:250]}')
    return kept[:6]


async def review_with_model(llm, user_text, draft, trace):
    """One model call. Returns (approved, problems, usable).

    usable=False when the answer could not be used: not JSON, or a rejection that does not
    quote the draft. Then the draft stands on the code checks alone."""
    content = (
        f"CUSTOMER MESSAGE:\n{user_text}\n\nDRAFT REPLY:\n{draft}\n\n"
        f"EVIDENCE:\n{build_evidence(trace)}"
    )
    messages = [{"role": "system", "content": CHECKER_PROMPT}, {"role": "user", "content": content}]
    for _ in range(2):  # one retry if the model's answer is not usable JSON
        try:
            reply = await asyncio.to_thread(llm.complete, messages, None, 0)
        except LLMError:
            return True, [], False
        verdict = parse_json_object(reply.content)
        if verdict is not None and isinstance(verdict.get("approved"), bool):
            if verdict["approved"]:
                return True, [], True
            problems = verified_problems(verdict.get("problems"), draft)
            if problems:
                return False, problems, True
            return True, [], False  # a rejection that points at nothing in the draft
    return True, [], False  # unusable: the code checks still stand
