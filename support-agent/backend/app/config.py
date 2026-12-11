"""Application configuration loaded from environment variables."""

import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from agent.context_manager import budget_from_env
from app.operator import load_operator_settings

# backend/app/config.py -> parents[1] is backend/ (/app in the image): it holds servers.json.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent


def configure_logging() -> None:
    """Show the app's INFO key-value lines (component=... event=...) on stderr, once.

    Only the `app` logger tree is raised to INFO, so third-party libraries stay quiet.
    """
    app_logger = logging.getLogger("app")
    if not any(getattr(h, "support_agent", False) for h in app_logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        handler.support_agent = True
        app_logger.addHandler(handler)
    app_logger.setLevel(logging.INFO)


def frontend_dist_dir() -> Path | None:
    """The built frontend under the project root, or None when it has not been built."""
    dist_dir = REPO_ROOT / "frontend" / "dist"
    return dist_dir if dist_dir.is_dir() else None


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
MAX_CONTEXT_CHARS = budget_from_env()  # below 8,000 stops start-up (NFR6.11)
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
# Operator mode (u5): off unless OPERATOR_MODE=on; a wrong configuration stops start-up here.
OPERATOR = load_operator_settings()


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
    {
        "1": "auto",
        "true": "auto",
        "yes": "auto",
        "on": "auto",
        "0": "off",
        "false": "off",
        "no": "off",
    },
)
