"""Skeleton check pass conditions (FR11.6, BR4.1-BR4.5, NFR8.10).

Drives the check's pure functions with scripted events shaped like the real SSE stream:
no network, no LLM.
"""

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
if not (SCRIPTS / "skeleton_check.py").is_file():
    # The backend image holds backend/ only; verify.sh runs the check itself on the host.
    pytest.skip(
        "support-agent/scripts is not in this tree (backend image)", allow_module_level=True
    )
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import skeleton_check  # noqa: E402
from skeleton_check import evaluate  # noqa: E402

READY = (
    200,
    {
        "status": "ready",
        "ready": True,
        "database": "up",
        "missing": [],
        "servers": {n: "up" for n in ("orders", "payments", "shipping", "tickets", "knowledge")},
    },
)
LLM = {
    "ok": True,
    "provider": "gemini",
    "model": "m",
    "agents": {"triage": "auto", "checker": "auto"},
}
REPLY = "You can return most items within 30 days of delivery (returns_and_refunds.md)."


def search(*sources):
    return {
        "type": "tool_end",
        "id": "c1",
        "tool": "search_policy",
        "server": "knowledge",
        "arguments": {"query": "return window"},
        "result": {
            "success": True,
            "status": "ok",
            "confident": True,
            "results": [{"source": s, "heading": "h", "content": "c"} for s in sources],
        },
    }


def check(approved=True):
    return {"type": "check", "stage": "model", "approved": approved, "problems": []}


def reply(text=REPLY, stopped="final"):
    return {
        "type": "reply",
        "text": text,
        "stopped": stopped,
        "steps": 3,
        "error": None,
        "revised": False,
        "model": "m",
        "elapsed_ms": 900,
    }


def happy():
    return [{"type": "start"}, search("returns_and_refunds.md", "faq.md"), check(), reply()]


def test_grounded_approved_final_reply_passes():
    assert evaluate(READY, LLM, happy()) == []


def test_thirty_day_window_wording_passes():
    events = [search("returns_and_refunds.md"), check(), reply("There is a 30-day window.")]
    assert evaluate(READY, LLM, events) == []


def test_passage_only_from_faq_is_not_grounded():
    events = [search("faq.md"), check(), reply()]
    failures = evaluate(READY, LLM, events)
    assert len(failures) == 1 and "not grounded" in failures[0]


def test_no_approved_check_fails_not_approved():
    failures = evaluate(READY, LLM, [search("returns_and_refunds.md"), check(False), reply()])
    assert len(failures) == 1 and "not approved" in failures[0]


def test_checker_off_fails_with_clear_reason_instead_of_not_approved():
    llm = {**LLM, "agents": {"triage": "auto", "checker": "off"}}
    failures = evaluate(READY, llm, [search("returns_and_refunds.md"), reply()])
    assert any("checker is off" in f for f in failures)
    assert not any("not approved" in f for f in failures)


def test_stopped_reply_is_not_final():
    failures = evaluate(
        READY, LLM, [search("returns_and_refunds.md"), check(), reply(stopped="max_steps")]
    )
    assert len(failures) == 1 and "max_steps" in failures[0]


def test_reply_without_thirty_days_fails():
    events = [search("returns_and_refunds.md"), check(), reply("Returns are possible for a month.")]
    failures = evaluate(READY, LLM, events)
    assert failures == ["answer does not state the return window (30 days)"]


def test_error_event_fails_naming_the_message():
    events = [{"type": "error", "message": "Agent failed: boom"}]
    failures = evaluate(READY, LLM, events)
    assert any("Agent failed: boom" in f for f in failures)


def test_not_ready_fails_naming_missing_servers_and_skips_chat_checks():
    not_ready = (
        503,
        {
            "status": "not_ready",
            "ready": False,
            "database": "up",
            "servers": {"orders": "up", "knowledge": "down", "tickets": "down"},
            "missing": ["knowledge", "tickets"],
        },
    )
    failures = evaluate(not_ready, LLM, None)
    assert failures == ["not ready (HTTP 503): database up, missing servers: knowledge, tickets"]


def test_every_failure_is_listed_not_just_the_first():
    events = [search("faq.md"), check(False), reply("Sorry, I am not sure.", stopped="llm_error")]
    failures = evaluate(READY, LLM, events)
    assert len(failures) == 4


def test_llm_not_configured_is_a_named_precondition():
    failures = evaluate(READY, {"ok": False, "error": "GEMINI_API_KEY is not set"}, None)
    assert failures == ["LLM not configured: GEMINI_API_KEY is not set"]


def test_sse_lines_parse_into_events_ignoring_keep_alives():
    lines = [
        b'data: {"type": "start"}\n',
        b"\n",
        b": keep-alive\n",
        b"\n",
        b'data: {"type": "reply", "text": "x"}\n',
        b"\n",
    ]
    assert list(skeleton_check.parse_sse(lines)) == [
        {"type": "start"},
        {"type": "reply", "text": "x"},
    ]


class FakeBackend:
    """A tiny local HTTP stand-in for the backend: scripted ready, llm and SSE answers."""

    def __init__(self, ready=READY, llm=LLM, streams=None):
        import http.server
        import json
        import threading

        self.ready, self.llm = ready, llm
        self.streams = list(streams or [happy()])
        self.chats = 0
        fake = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def _json(self, code, body):
                data = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path == "/health/ready":
                    self._json(*fake.ready)
                else:
                    self._json(200, fake.llm)

            def do_POST(self):
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
                if self.path == "/api/chat/start":
                    self._json(200, {"session_id": "s1", "email": "ravi@example.com"})
                    return
                fake.chats += 1
                events = fake.streams.pop(0)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(b": keep-alive\n\n")
                for event in events:
                    self.wfile.write(f"data: {json.dumps(event)}\n\n".encode())

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def __exit__(self, *_exc):
        self.server.shutdown()
        self.server.server_close()


def run_main(monkeypatch, fake):
    monkeypatch.setattr(skeleton_check, "RETRY_DELAY_S", 0)
    with fake as url:
        monkeypatch.setattr(skeleton_check, "BASE_URL", url)
        return skeleton_check.main()


def test_main_passes_against_a_healthy_stack(monkeypatch, capsys):
    fake = FakeBackend()
    assert run_main(monkeypatch, fake) == 0
    out = capsys.readouterr().out
    assert "skeleton check passed" in out and "30 days" in out
    assert fake.chats == 1


def test_main_passes_on_a_console_that_cannot_encode_the_reply(monkeypatch):
    import io

    console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", console)
    text = "You have a 30‑day window — returns_and_refunds.md ✅"
    fake = FakeBackend(streams=[[search("returns_and_refunds.md"), check(), reply(text)]])
    assert run_main(monkeypatch, fake) == 0
    console.flush()
    assert b"skeleton check passed" in console.buffer.getvalue()


def test_unicode_hyphen_thirty_day_wording_passes():
    events = [search("returns_and_refunds.md"), check(), reply("A 30‑day return window.")]
    assert evaluate(READY, LLM, events) == []


def test_main_fails_without_chatting_when_not_ready(monkeypatch, capsys):
    not_ready = (
        503,
        {"status": "not_ready", "ready": False, "database": "down", "servers": {}, "missing": []},
    )
    fake = FakeBackend(ready=not_ready)
    assert run_main(monkeypatch, fake) == 1
    assert fake.chats == 0
    assert "not ready (HTTP 503): database down" in capsys.readouterr().out


def test_main_retries_once_after_a_temporary_provider_error(monkeypatch, capsys):
    rate_limited = [
        {"type": "llm_error", "message": "429 rate limit"},
        reply("Sorry, try again later.", stopped="llm_error"),
    ]
    fake = FakeBackend(streams=[rate_limited, happy()])
    assert run_main(monkeypatch, fake) == 0
    assert fake.chats == 2
    assert "retrying once" in capsys.readouterr().out


def test_main_reports_a_permanent_provider_error_without_retry(monkeypatch, capsys):
    broken = [{"type": "error", "message": "invalid API key"}]
    fake = FakeBackend(streams=[broken, happy()])
    assert run_main(monkeypatch, fake) == 1
    assert fake.chats == 1
    assert "error event: invalid API key" in capsys.readouterr().out


def test_main_fails_clearly_when_backend_is_unreachable(monkeypatch, capsys):
    monkeypatch.setattr(skeleton_check, "BASE_URL", "http://127.0.0.1:9")
    assert skeleton_check.main() == 1
    assert "backend not reachable" in capsys.readouterr().out


def test_rate_limit_or_temporary_provider_error_is_retryable():
    assert skeleton_check.is_temporary([{"type": "llm_error", "message": "429 rate limit"}])
    assert skeleton_check.is_temporary([{"type": "error", "message": "503 Service Unavailable"}])
    assert not skeleton_check.is_temporary([{"type": "error", "message": "invalid API key"}])
    assert not skeleton_check.is_temporary(happy())
