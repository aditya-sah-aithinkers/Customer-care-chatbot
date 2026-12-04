"""Application configuration loaded from environment variables."""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent


def load_env() -> None:
    """Load .env from backend/ or repository root without failing if absent."""
    for candidate in (BACKEND_ROOT / ".env", REPO_ROOT / ".env"):
        if candidate.exists():
            load_dotenv(candidate)
            return
    load_dotenv()


load_env()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://support:support@localhost:5432/shop",
)
DEMO_CUSTOMERS = [
    "ravi@example.com",
    "mina@example.com",
    "john@example.com",
    "sara@example.com",
    "lena@example.com",
    "omar@example.com",
]
MAX_CHAT_SESSIONS = int(os.getenv("MAX_CHAT_SESSIONS", "200"))
MAX_CONTEXT_CHARS = int(os.getenv("MAX_CONTEXT_CHARS", "28000"))
KEEP_RECENT_MESSAGES = int(os.getenv("KEEP_RECENT_MESSAGES", "8"))

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
    ).split(",")
    if origin.strip()
]
SERVE_STATIC = os.getenv("SERVE_STATIC", "false").strip().lower() in {"1", "true", "yes"}


def _mode(name: str, allowed: tuple[str, ...], aliases: dict[str, str] | None = None) -> str:
    value = (os.getenv(name) or "auto").strip().lower()
    value = (aliases or {}).get(value, value)
    if value not in allowed:
        print(f"{name}={value!r} is not one of {'/'.join(allowed)}: using auto", file=sys.stderr)
        return "auto"
    return value


AGENT_CHECKER = _mode("AGENT_CHECKER", ("auto", "full", "code", "off"))
AGENT_TRIAGE = _mode(
    "AGENT_TRIAGE",
    ("auto", "model", "off"),
    {"1": "auto", "true": "auto", "yes": "auto", "on": "auto", "0": "off", "false": "off", "no": "off"},
)
