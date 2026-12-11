"""Tests for the agent harness: the LLM wrapper, its configuration and the message helpers.

A scripted stand-in plays the language model (so no API key, no internet, fully repeatable).
The tests that run the agent loop against the five real MCP server processes are in
test_agent_mcp.py. These tests prove the PLUMBING and the SAFETY RULES. They say nothing
about how smart a real model is: measure that with the eval tickets.
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import openai
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripted import msg_text  # noqa: E402

from agent import llm as llm_module  # noqa: E402
from agent.llm import LLM, LLMConfig, LLMError, load_config  # noqa: E402
from agent.mcp_tools import clean_schema  # noqa: E402
from agent.policy_agent import _assistant_dict, _strip_thinking  # noqa: E402

# ------------------------------------------------------------ unit: helpers ---


def test_schema_cleaning():
    schema = {
        "type": "object",
        "title": "X",
        "properties": {
            "a": {"title": "A", "type": "string"},
            "b": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None, "title": "B"},
            "n": {"type": "integer", "default": 4, "title": "N"},
        },
    }
    out = clean_schema(schema)
    assert "title" not in json.dumps(out) and "anyOf" not in json.dumps(out)
    assert out["properties"]["b"] == {"type": "string"}
    assert out["properties"]["n"]["default"] == 4


def test_thinking_is_stripped_and_extras_are_kept():
    assert (
        _strip_thinking("<think>secret plan</think>\nYour refund is done.")
        == "Your refund is done."
    )
    call = SimpleNamespace(
        id="c1",
        extra_content={"google": {"thought_signature": "abc"}},
        function=SimpleNamespace(name="x", arguments="{}"),
    )
    out = _assistant_dict(SimpleNamespace(content=None, tool_calls=[call]))
    assert out["tool_calls"][0]["extra_content"]["google"]["thought_signature"] == "abc"
    assert out["content"] == ""


def test_config_loading(monkeypatch):
    for var in (
        "LLM_PROVIDER",
        "GEMINI_API_KEY",
        "GROQ_API_KEY",
        "LLM_MODEL",
        "LLM_BASE_URL",
        "LLM_API_KEY",
        "LLM_MIN_INTERVAL",
    ):
        monkeypatch.delenv(var, raising=False)
    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        load_config()  # default provider needs its key
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    cfg = load_config()
    assert cfg.api_key == "ollama" and "11434" in cfg.base_url and cfg.min_interval == 0
    monkeypatch.setenv("LLM_MODEL", "qwen3:14b")
    assert load_config().model == "qwen3:14b"
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_x")
    assert load_config().base_url == "https://api.groq.com/openai/v1"
    monkeypatch.setenv("LLM_PROVIDER", "custom")
    with pytest.raises(LLMError, match="LLM_BASE_URL"):
        load_config()
    monkeypatch.setenv("LLM_PROVIDER", "nonsense")
    with pytest.raises(LLMError, match="Unknown"):
        load_config()


def _rate_limit_error():
    response = httpx.Response(
        429, headers={"retry-after": "7"}, request=httpx.Request("POST", "http://x")
    )
    return openai.RateLimitError("slow down", response=response, body=None)


def test_llm_waits_and_retries_on_rate_limit(monkeypatch):
    slept = []
    monkeypatch.setattr(llm_module.time, "sleep", lambda s: slept.append(s))
    good = SimpleNamespace(choices=[SimpleNamespace(message=msg_text("hi"))])
    calls = {"n": 0}

    def create(**kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise _rate_limit_error()
        return good

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    llm = LLM(LLMConfig("t", "http://x", "k", "m", 0.0), client=client)
    assert llm.complete([{"role": "user", "content": "hello"}]).content == "hi"
    assert calls["n"] == 2 and slept == [7.0]  # it obeyed the provider's retry-after


def test_llm_gives_up_with_a_clear_error(monkeypatch):
    monkeypatch.setattr(llm_module.time, "sleep", lambda s: None)

    def always_limited(**kwargs):
        raise _rate_limit_error()

    client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=always_limited))
    )
    llm = LLM(LLMConfig("t", "http://x", "k", "m", 0.0), client=client)
    with pytest.raises(LLMError, match="Free-tier limit"):
        llm.complete([{"role": "user", "content": "hello"}])

    def unauthorized(**kwargs):
        response = httpx.Response(401, request=httpx.Request("POST", "http://x"))
        raise openai.AuthenticationError("bad key", response=response, body=None)

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=unauthorized)))
    with pytest.raises(LLMError, match="401"):
        LLM(LLMConfig("t", "http://x", "k", "m", 0.0), client=client).complete([])


def _status_error(code):
    response = httpx.Response(code, request=httpx.Request("POST", "http://x"))
    return openai.APIStatusError(
        f"error {code}", response=response, body={"error": {"message": "This model is busy"}}
    )


def test_overloaded_model_falls_back_to_the_next_one(monkeypatch):
    monkeypatch.setattr(llm_module.time, "sleep", lambda s: None)
    asked = []

    def create(**kwargs):
        asked.append(kwargs["model"])
        if kwargs["model"] == "main":
            raise _status_error(503)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg_text("hi"))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    config = LLMConfig("t", "http://x", "k", "main", 0.0, fallback_models=["backup"])
    llm = LLM(config, client=client)
    assert llm.complete([]).content == "hi"
    assert asked == ["main", "main", "main", "backup"] and llm.last_model == "backup"

    def always_busy(**kwargs):
        raise _status_error(503)

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=always_busy)))
    with pytest.raises(LLMError, match="busy"):
        LLM(LLMConfig("t", "http://x", "k", "m", 0.0), client=client).complete([])


def test_ollama_defaults_and_empty_model(monkeypatch):
    for var in (
        "LLM_MODEL",
        "LLM_REASONING_EFFORT",
        "LLM_TIMEOUT",
        "LLM_FALLBACK_MODELS",
        "LLM_BASE_URL",
        "LLM_MIN_INTERVAL",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("LLM_MODEL", "")  # empty means "use the default"
    cfg = load_config()
    assert cfg.model == "qwen3:8b" and cfg.reasoning_effort == "none" and cfg.timeout >= 300
    monkeypatch.setenv("LLM_REASONING_EFFORT", "default")
    assert load_config().reasoning_effort is None

    sent = {}

    def create(**kwargs):
        sent.update(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg_text("ok"))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    LLM(LLMConfig("ollama", "u", "k", "m", 0.0, reasoning_effort="none"), client=client).complete(
        []
    )
    assert sent["reasoning_effort"] == "none"
