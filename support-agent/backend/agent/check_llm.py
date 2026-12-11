"""
Check that your chosen model works, and can call tools, BEFORE building on it.

    python -m agent.check_llm                 # 3 quick checks
    python -m agent.check_llm --list-models   # show the model names your provider offers now

Run it from backend/. `python agent/check_llm.py`, the form the model error messages name,
works too.

Not every model can call tools. A model that fails check 3 is not usable for this project,
however good it is at chatting.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

if __name__ == "__main__" and not __package__:
    # Run as a file: start again as a module so imports work by package name.
    backend = Path(__file__).resolve().parents[1]
    command = [sys.executable, "-m", "agent.check_llm", *sys.argv[1:]]
    sys.exit(subprocess.run(command, cwd=backend, check=False).returncode)

from agent.llm import LLM, LLMError  # noqa: E402

PROBE_TOOL = {
    "type": "function",
    "function": {
        "name": "get_order_total",
        "description": "Get the total price of an order by its order number.",
        "parameters": {
            "type": "object",
            "properties": {"order_id": {"type": "string", "description": "The order number"}},
            "required": ["order_id"],
        },
    },
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--list-models", action="store_true")
    args = parser.parse_args()

    try:
        llm = LLM()
    except LLMError as err:
        print(f"Setup problem: {err}")
        sys.exit(2)
    cfg = llm.config
    print(f"Provider: {cfg.provider}   model: {cfg.model}\nEndpoint: {cfg.base_url}")
    print(
        f"Timeout: {cfg.timeout:.0f}s   "
        f"reasoning_effort: {cfg.reasoning_effort or 'provider default'}"
        f"   fallbacks: {', '.join(cfg.fallback_models) or 'none'}\n"
    )

    if args.list_models:
        try:
            for model in llm.client.models.list():
                print(" ", model.id)
        except Exception as err:
            print(f"Could not list models: {err}")
            sys.exit(1)
        return

    failures = 0
    try:
        reply = llm.complete([{"role": "user", "content": "Reply with the single word: ready"}])
        print(
            f"1. Connects and answers ........ PASS   ({(reply.content or '').strip()[:40]!r}"
            f" from {llm.last_model})"
        )
    except LLMError as err:
        print(f"1. Connects and answers ........ FAIL   {err}")
        sys.exit(1)

    messages = [
        {"role": "user", "content": "What is the total of order A100? Use the tool to find out."}
    ]
    try:
        first = llm.complete(messages, [PROBE_TOOL])
        calls = first.tool_calls or []
        good = bool(calls) and calls[0].function.name == "get_order_total"
        args_ok = False
        if good:
            try:
                args_ok = "A100" in json.loads(calls[0].function.arguments).get("order_id", "")
            except ValueError:
                args_ok = False
        print(
            f"2. Asks for a tool call ........ {'PASS' if good else 'FAIL'}"
            + ("" if good else "   (the model answered in text instead of calling the tool)")
        )
        print(f"   Fills in the arguments ...... {'PASS' if args_ok else 'FAIL'}")
        failures += (not good) + (not args_ok)
        if good:
            assistant_call = {
                "id": calls[0].id,
                "type": "function",
                "function": {
                    "name": "get_order_total",
                    "arguments": calls[0].function.arguments,
                },
            }
            extra = getattr(calls[0], "extra_content", None)
            if extra:
                assistant_call["extra_content"] = extra
            messages.append(
                {
                    "role": "assistant",
                    "content": first.content or "",
                    "tool_calls": [assistant_call],
                }
            )
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": calls[0].id,
                    "content": json.dumps({"order_id": "A100", "total": "42.50"}),
                }
            )
            final = llm.complete(messages, [PROBE_TOOL])
            used = "42.5" in (final.content or "")
            print(
                f"3. Uses the tool result ........ {'PASS' if used else 'FAIL'}"
                f"   ({(final.content or '').strip()[:60]!r})"
            )
            failures += not used
    except LLMError as err:
        print(f"2. Tool calling ................ FAIL   {err}")
        failures += 1

    print(
        "\nResult:",
        "this model is usable for the agent."
        if not failures
        else "this model is NOT reliable for tool calling. Try another model (--list-models).",
    )
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
