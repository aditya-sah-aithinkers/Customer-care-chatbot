"""The language model, behind one small interface.

Almost every free provider speaks the same "OpenAI-style" API, so one client works for all.
You choose the provider in .env, no code changes:

    LLM_PROVIDER=gemini      GEMINI_API_KEY=...     (Google AI Studio free tier)
    LLM_PROVIDER=groq        GROQ_API_KEY=...       (Groq free tier)
    LLM_PROVIDER=ollama      (no key)               (a model running on your own computer)
    LLM_PROVIDER=custom      LLM_BASE_URL, LLM_API_KEY, LLM_MODEL   (OpenRouter, anything else)

Free tiers cap requests per minute and per day, so this wrapper spaces calls out
(LLM_MIN_INTERVAL seconds) and waits and retries when the provider says "slow down" (HTTP 429)
or "overloaded" (HTTP 503). If the main model stays unavailable, the fallback models are
tried in order (LLM_FALLBACK_MODELS, comma separated).

Local models: qwen3 "thinks" before answering, which on a CPU takes minutes per reply.
For Ollama thinking is switched off by default (LLM_REASONING_EFFORT=none); set
LLM_REASONING_EFFORT=default to turn it back on.

Model names change often: use `python agent/check_llm.py --list-models` to see current ones,
then set LLM_MODEL.
"""

import contextvars
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
for _env_path in (ROOT / ".env", ROOT.parent / ".env"):
    if _env_path.exists():
        load_dotenv(_env_path)
        break

# Starting points only. Model names and free limits change: check the provider's page.
#   timeout     seconds to wait for one answer (a local model on a CPU is slow)
#   reasoning   "none" switches off "thinking" (qwen3 on a CPU spends minutes thinking otherwise)
#   fallbacks   tried in order when the main model is overloaded (503) or not found (404)
PRESETS = {
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "key_env": "GEMINI_API_KEY",
        "model": "gemini-3.8-flash",
        "min_interval": 4.0,
        "timeout": 90,
        "reasoning": None,
        "fallbacks": ["gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-flash-latest"],
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "key_env": "GROQ_API_KEY",
        "model": "llama-3.3-70b-versatile",
        "min_interval": 2.0,
        "timeout": 90,
        "reasoning": None,
        "fallbacks": [],
    },
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "key_env": None,
        "model": "qwen3:8b",
        "min_interval": 0.0,
        "timeout": 600,
        "reasoning": "none",
        "fallbacks": [],
    },
}

RETRYABLE_STATUS = {500, 502, 503, 504}

# Per-task call counter. One LLM object is shared by every web chat, so llm.calls alone cannot
# say what ONE customer message cost. start_counting() gives the current async task (and the
# threads it starts with asyncio.to_thread, which copy the context) its own counter.
_turn_calls = contextvars.ContextVar("llm_turn_calls", default=None)


def start_counting():
    """Count the model calls made from here on in this task. Returns a box: box[0] is the count."""
    box = [0]
    _turn_calls.set(box)
    return box


class LLMError(Exception):
    """The model could not be reached or refused the request."""


@dataclass
class LLMConfig:
    provider: str
    base_url: str
    api_key: str
    model: str
    min_interval: float
    timeout: float = 90.0
    reasoning_effort: str | None = None
    fallback_models: list = field(default_factory=list)

    @property
    def models(self):
        """The main model first, then the fallbacks (no duplicates)."""
        return list(dict.fromkeys([self.model, *self.fallback_models]))


def _env(name, default=None):
    """Like os.getenv, but an empty value (LLM_MODEL=) counts as not set."""
    value = (os.getenv(name) or "").strip()
    return value if value else default


def _reasoning(default):
    value = _env("LLM_REASONING_EFFORT", default)
    return None if value in (None, "default", "auto") else value


def _fallbacks(default):
    value = os.getenv("LLM_FALLBACK_MODELS")
    if value is None:
        return list(default)
    return [m.strip() for m in value.split(",") if m.strip()]


def load_config():
    provider = _env("LLM_PROVIDER", "gemini").lower()
    if provider == "custom":
        missing = [v for v in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL") if not _env(v)]
        if missing:
            raise LLMError(f"LLM_PROVIDER=custom needs these in .env: {', '.join(missing)}")
        return LLMConfig(
            "custom",
            _env("LLM_BASE_URL"),
            _env("LLM_API_KEY"),
            _env("LLM_MODEL"),
            float(_env("LLM_MIN_INTERVAL", "2")),
            float(_env("LLM_TIMEOUT", "120")),
            _reasoning(None),
            _fallbacks([]),
        )
    if provider not in PRESETS:
        raise LLMError(f"Unknown LLM_PROVIDER '{provider}'. Use: {', '.join(PRESETS)}, custom")
    preset = PRESETS[provider]
    key = _env(preset["key_env"], "") if preset["key_env"] else "ollama"
    if not key:
        raise LLMError(f"Set {preset['key_env']} in your .env file (see AGENT_SETUP.md).")
    return LLMConfig(
        provider=provider,
        base_url=_env("LLM_BASE_URL", preset["base_url"]),
        api_key=key,
        model=_env("LLM_MODEL", preset["model"]),
        min_interval=float(_env("LLM_MIN_INTERVAL", preset["min_interval"])),
        timeout=float(_env("LLM_TIMEOUT", preset["timeout"])),
        reasoning_effort=_reasoning(preset["reasoning"]),
        fallback_models=_fallbacks(preset["fallbacks"]),
    )


def _retry_after(error):
    try:
        return float(error.response.headers.get("retry-after"))
    except (AttributeError, TypeError, ValueError):
        return None


def _error_text(err):
    """The provider's own error message if there is one, not just 'Error code: 503'."""
    body = getattr(err, "body", None)
    if isinstance(body, list) and body:
        body = body[0]
    if isinstance(body, dict):
        inner = body.get("error", body)
        if isinstance(inner, dict) and inner.get("message"):
            return str(inner["message"])
    return str(getattr(err, "message", err))


class _TryNextModel(Exception):
    """This model failed in a way another model might not (overloaded, missing, too slow)."""

    def __init__(self, error):
        super().__init__(str(error))
        self.error = error


class LLM:
    def __init__(self, config=None, client=None):
        self.config = config or load_config()
        if client is None:
            from openai import OpenAI

            # max_retries=0: we do our own waiting below, so we can respect free-tier limits
            client = OpenAI(
                base_url=self.config.base_url,
                api_key=self.config.api_key,
                timeout=self.config.timeout,
                max_retries=0,
            )
        self.client = client
        self._last_call = 0.0
        self.last_model = self.config.model  # the model that answered last (may be a fallback)
        self.calls = 0  # how many model calls were made (a free tier counts these)

    def _pace(self):
        wait = self.config.min_interval - (time.monotonic() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        self._last_call = time.monotonic()

    def _hint(self, status, model):
        if status == 404:
            return (
                f" Model '{model}' is not available at {self.config.provider}. Check LLM_MODEL "
                "in .env (an Ollama model name left in place with LLM_PROVIDER=gemini causes "
                "this) or run: python agent/check_llm.py --list-models"
            )
        if status in (401, 403):
            return " The API key was rejected: check the key in .env."
        if status in RETRYABLE_STATUS:
            return " The provider is overloaded or down right now: try again in a minute."
        return ""

    def complete(self, messages, tools=None, temperature=None):
        """Send the conversation, get the model's next message (text and/or tool calls).

        Tries the main model, then each fallback model. Each model gets a few attempts:
        rate limits and temporary server errors (500/502/503/504) are waited out and retried.
        temperature: optional, 0 = as consistent as possible (triage and the checker use it).
        """
        last_error = None
        for model in self.config.models:
            try:
                message = self._complete_with(model, messages, tools, temperature)
                self.last_model = model
                return message
            except _TryNextModel as err:
                last_error = err.error
        raise last_error or LLMError("The model did not answer.")

    def _complete_with(self, model, messages, tools, temperature=None):
        import openai

        kwargs = {"model": model, "messages": messages}
        if tools:
            kwargs.update(tools=tools, tool_choice="auto")
        if self.config.reasoning_effort:
            kwargs["reasoning_effort"] = self.config.reasoning_effort
        if temperature is not None:
            kwargs["temperature"] = temperature

        for attempt in range(4):
            self._pace()
            try:
                response = self.client.chat.completions.create(**kwargs)
                self.calls += 1
                box = _turn_calls.get()
                if box is not None:
                    box[0] += 1
                if not getattr(response, "choices", None):
                    raise _TryNextModel(LLMError(f"{model} returned an empty answer."))
                return response.choices[0].message
            except openai.RateLimitError as err:
                if attempt == 3:
                    raise _TryNextModel(
                        LLMError(
                            "The provider keeps saying 'too many requests'. Free-tier limit "
                            "reached: wait a minute (or until tomorrow), or raise "
                            "LLM_MIN_INTERVAL."
                        )
                    ) from err
                time.sleep(_retry_after(err) or 5 * 2**attempt)
            except openai.APITimeoutError as err:
                # a slow model will be just as slow on a retry: move on
                raise _TryNextModel(
                    LLMError(
                        f"{model} did not answer within {self.config.timeout:.0f}s. "
                        "A local model on a CPU can be slow: "
                        "raise LLM_TIMEOUT, or use a smaller model."
                    )
                ) from err
            except openai.APIConnectionError as err:
                if attempt >= 1:
                    hint = (
                        " Is Ollama running? Start it with: ollama serve"
                        if self.config.provider == "ollama"
                        else ""
                    )
                    raise LLMError(f"Could not reach {self.config.base_url}: {err}.{hint}") from err
                time.sleep(2)
            except openai.APIStatusError as err:
                error = LLMError(
                    f"{self.config.provider} returned {err.status_code} for {model}: "
                    f"{_error_text(err)[:300]}{self._hint(err.status_code, model)}"
                )
                if err.status_code in RETRYABLE_STATUS:
                    if attempt < 2:
                        time.sleep(2 * 2**attempt)
                        continue
                    raise _TryNextModel(error) from err
                if err.status_code == 404:
                    raise _TryNextModel(error) from err
                raise error from err
        raise _TryNextModel(LLMError("The model did not answer."))  # pragma: no cover
