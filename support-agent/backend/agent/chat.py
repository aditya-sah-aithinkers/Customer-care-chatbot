"""
Talk to the support agent in your terminal. Each message goes through triage, the policy
agent and the checker, and you see each step live with how long it took.

    python agent/chat.py --email ravi@example.com
    python agent/chat.py --email mina@example.com --quiet         # hide behind-the-scenes lines
    python agent/chat.py --email mina@example.com --checker full  # model review on every reply
    python agent/chat.py --email mina@example.com --triage model  # always classify with the model
    python agent/chat.py --email mina@example.com --triage off --checker off  # old single agent

You are "signed in" as the email you pass. The agent can only touch that customer's orders.
Try (as ravi):  "Where is my order E1001?"   "I want to return order E1001, it is too small"
                "What is your return policy for gift cards?"
Type 'exit' to quit. Run  python db/seed.py && python db/apply_migrations.py  to reset the data.
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.llm import LLM, LLMError  # noqa: E402
from agent.mcp_tools import McpTools  # noqa: E402
from agent.orchestrator import CHECKER_MODES, TRIAGE_MODES, SupportOrchestrator  # noqa: E402

AGENT_NAMES = {"triage": "Triage", "policy": "Policy agent", "checker": "Checker"}


def describe(step):
    args = (
        {
            k: v
            for k, v in step["arguments"].items()
            if k not in ("customer_email", "idempotency_key")
        }
        if isinstance(step["arguments"], dict)
        else step["arguments"]
    )
    result = step["result"]
    outcome = "ok" if result.get("success") else result.get("code", "failed")
    extra = f" ({result['status']})" if result.get("status") else ""
    return f"{step['tool']}({json.dumps(args, default=str)[:90]}) -> {outcome}{extra}"


class LivePrinter:
    """Prints the orchestrator's progress events as they happen."""

    def __init__(self):
        self.started = time.perf_counter()

    def line(self, text):
        print(f"   {time.perf_counter() - self.started:6.1f}s  {text}", flush=True)

    def __call__(self, event):
        kind = event["type"]
        if kind == "stage":
            self.line(f"[{AGENT_NAMES.get(event['agent'], event['agent'])}]")
        elif kind == "triage":
            order = f", order {event['order_id']}" if event.get("order_id") else ""
            how = "rules, no model call" if event.get("source") == "rules" else "model"
            state = "" if event.get("ok") else " (unclear, ignored)"
            self.line(f"  intent {event['intent']}{order} ({how}){state}")
        elif kind == "thinking":
            self.line(f"  model step {event['step']}")
        elif kind == "tool_end":
            step = {
                "tool": event["tool"],
                "arguments": event["arguments"],
                "result": event["result"],
            }
            self.line(f"  {describe(step)}  [{event.get('elapsed_ms', 0)} ms]")
        elif kind == "check":
            state = "approved" if event["approved"] else "REJECTED"
            review = "code + model review" if event["stage"] == "model" else "code checks"
            note = (
                "" if event.get("usable", True) else " (model review unusable, code checks stand)"
            )
            self.line(f"  {state} by {review}{note}")
            for problem in event["problems"]:
                self.line(f"    - {problem}")
        elif kind == "revise":
            self.line("  the policy agent is revising its reply")
        elif kind == "llm_error":
            self.line(f"  model error: {event['message'][:200]}")


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--email", required=True, help="the signed-in customer, e.g. ravi@example.com"
    )
    parser.add_argument("--quiet", action="store_true", help="do not show the steps")
    parser.add_argument(
        "--checker",
        choices=CHECKER_MODES,
        default="auto",
        help="auto = code checks, plus a model review for policy answers (default)",
    )
    parser.add_argument(
        "--triage",
        choices=TRIAGE_MODES,
        default="auto",
        help="auto = keyword rules first, the model only when unsure (default)",
    )
    parser.add_argument("--no-triage", action="store_true", help="same as --triage off")
    args = parser.parse_args()

    try:
        llm = LLM()
    except LLMError as err:
        print(f"Setup problem: {err}")
        return

    async with McpTools() as tools:
        down = [name for name, state in tools.status.items() if state != "up"]
        if down:
            print(f"Warning: these servers did not start: {', '.join(down)} {tools.errors}")
        agent = SupportOrchestrator(
            tools,
            llm,
            args.email,
            checker=args.checker,
            triage="off" if args.no_triage else args.triage,
        )
        print(
            f"Signed in as {args.email} | model {llm.config.provider}/{llm.config.model} "
            f"| {len(tools.tools)} tools | type 'exit' to quit"
        )
        while True:
            try:
                text = (await asyncio.to_thread(input, "\nYou: ")).strip()
            except (EOFError, KeyboardInterrupt):
                break
            if text.lower() in ("exit", "quit"):
                break
            if not text:
                continue
            printer = None if args.quiet else LivePrinter()
            turn = await agent.handle(text, on_event=printer)
            if printer:
                printer.line(f"{turn.llm_calls} model calls")
            print(f"\nAssistant: {turn.reply}")
            if turn.stopped not in ("final", "off_topic"):
                print(f"   (stopped: {turn.stopped})")


if __name__ == "__main__":
    asyncio.run(main())
