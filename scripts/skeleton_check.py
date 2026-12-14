"""
Walking-skeleton check: one policy question through the running stack, end to end.

    python scripts/skeleton_check.py            # backend at http://127.0.0.1:8000
    SKELETON_BASE_URL=http://host:8000 python scripts/skeleton_check.py

Passes only when /health/ready is 200, the reply is grounded in a stored passage from
returns_and_refunds.md, the checker approved it, it finished normally and it states the
30-day return window. Prints every failed condition. Exit 0 = pass, 1 = fail.
Standard library only; prints no environment values.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

BASE_URL = os.getenv("SKELETON_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
CUSTOMER = "ravi@example.com"
QUESTION = "How long do I have to return an item?"
SOURCE = "returns_and_refunds.md"
CHAT_TIMEOUT_S = 120
RETRY_DELAY_S = 10
# "30 days", "30-day", "30 Days"; models also write the hyphen as U+2010/U+2011/U+2013.
THIRTY_DAYS = re.compile(r"\b30(\s*|[-‐‑–])days?\b", re.IGNORECASE)
TEMPORARY = re.compile(
    r"\b(429|500|502|503|504)\b|rate.?limit|temporar|overloaded|unavailable", re.IGNORECASE
)


def _preconditions(ready, llm_info) -> list[str]:
    failures = []
    code, body = ready
    if code != 200:
        missing = ", ".join(body.get("missing") or []) or "none"
        failures.append(
            f"not ready (HTTP {code}): database {body.get('database', '?')},"
            f" missing servers: {missing}"
        )
    if not llm_info.get("ok"):
        failures.append(f"LLM not configured: {llm_info.get('error', 'unknown error')}")
    elif (llm_info.get("agents") or {}).get("checker") == "off":
        failures.append("checker is off: the skeleton needs AGENT_CHECKER on")
    return failures


def _grounded(events) -> bool:
    for event in events:
        if event.get("type") == "tool_end" and event.get("tool") == "search_policy":
            results = (event.get("result") or {}).get("results") or []
            if any(r.get("source") == SOURCE for r in results):
                return True
    return False


def evaluate(ready, llm_info, events) -> list[str]:
    """Every failed condition; empty means pass. events=None means the chat was not run."""
    failures = _preconditions(ready, llm_info)
    if events is None:
        return failures
    checker_off = any(f.startswith("checker is off") for f in failures)
    for event in events:
        if event.get("type") == "error":
            failures.append(f"error event: {event.get('message', '')}")
    replies = [e for e in events if e.get("type") == "reply"]
    final = replies[-1] if replies else None
    if final is None:
        failures.append("no reply event")
    if not _grounded(events):
        failures.append(f"not grounded: no search_policy passage from {SOURCE}")
    approved = any(e.get("type") == "check" and e.get("approved") is True for e in events)
    if not approved and not checker_off:
        failures.append("not approved: no check event with approved=true")
    if final is not None:
        if final.get("stopped") != "final":
            failures.append(f"reply did not finish normally: stopped={final.get('stopped')}")
        if not THIRTY_DAYS.search(final.get("text") or ""):
            failures.append("answer does not state the return window (30 days)")
    return failures


def parse_sse(lines):
    """Yield the JSON events of a text/event-stream; comments (keep-alives) are skipped."""
    for raw in lines:
        line = raw.decode("utf-8", "replace").strip() if isinstance(raw, bytes) else raw.strip()
        if line.startswith("data:"):
            yield json.loads(line[5:].strip())


def is_temporary(events) -> bool:
    """A provider rate limit or temporary error, worth one retry."""
    return any(
        e.get("type") in ("error", "llm_error") and TEMPORARY.search(e.get("message") or "")
        for e in events
    )


def say(text: str) -> None:
    """Print, replacing characters the console cannot encode (Windows consoles use cp1252)."""
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(text.encode(encoding, "replace").decode(encoding))


def _request(path, payload=None, timeout=10):
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(
        f"{BASE_URL}{path}", data=data, headers={"Content-Type": "application/json"}
    )
    return urllib.request.urlopen(request, timeout=timeout)


def get_json(path):
    try:
        with _request(path) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"{}")


def chat_once() -> list[dict]:
    with _request("/api/chat/start", {"email": CUSTOMER}) as response:
        session_id = json.loads(response.read())["session_id"]
    deadline = time.monotonic() + CHAT_TIMEOUT_S
    events = []
    with _request(
        "/api/chat/stream", {"session_id": session_id, "message": QUESTION}, timeout=30
    ) as stream:
        for raw in stream:  # keep-alive comments arrive every 15 s, so this checks often
            if time.monotonic() > deadline:
                events.append({"type": "error", "message": f"timed out after {CHAT_TIMEOUT_S} s"})
                break
            events.extend(parse_sse([raw]))
    return events


def main() -> int:
    try:
        ready = get_json("/health/ready")
        llm_info = get_json("/api/llm")[1]
        events = None
        if not _preconditions(ready, llm_info):
            events = chat_once()
            if is_temporary(events) and not any(
                e.get("type") == "reply" and e.get("stopped") == "final" for e in events
            ):
                print(f"temporary provider error, retrying once in {RETRY_DELAY_S} s")
                time.sleep(RETRY_DELAY_S)
                events = chat_once()
    except (urllib.error.URLError, OSError, ValueError) as err:
        say(f"skeleton check failed: backend not reachable at {BASE_URL}: {err}")
        return 1
    failures = evaluate(ready, llm_info, events)
    if failures:
        say("skeleton check FAILED:")
        for failure in failures:
            say(f"  - {failure}")
        return 1
    reply = next(e for e in reversed(events) if e.get("type") == "reply")
    say("skeleton check passed")
    say(f"  reply: {(reply.get('text') or '')[:300]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
