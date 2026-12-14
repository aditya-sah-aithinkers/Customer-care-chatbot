"""Operator mode (u5, FR8.1): settings, the token check, the route guard and the mode-off 404.

The token is read only from the environment, held in memory and never logged, returned or
put in an error message (BR1.3, NFR5.4). The guard is a pure function of the settings and
one request header: no I/O, no per-client state (NFR5.10, NFR5.12).
"""

import hmac
import logging
import os
import re
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from app.schemas import OPERATOR_TOKEN_REQUIRED

log = logging.getLogger(__name__)

MIN_TOKEN_LENGTH = 32
MODES = ("on", "off")

# The one list of operator routes (entities.md, BR2.4). `{name}` entries match as a prefix.
OPERATOR_PATHS = (
    "/api/reset",
    "/api/call",
    "/api/gateway",
    "/api/gateway-demo",
    "/api/race",
    "/api/scenarios/run",
    "/api/db",
    "/api/db/{name}",
    "/api/tools",
    "/api/audit",
    "/api/refunds",
    "/api/escalations",
    "/api/outbox",
    "/api/lost-reports",
)
# Every other route must be listed here to be public (BR2.4; tests/app/test_route_inventory.py).
PUBLIC_PATHS = (
    "/api/llm",
    "/api/customers",
    "/api/chat/start",
    "/api/chat/stream",
    "/api/operator/status",
    "/health/live",
    "/health/ready",
)
# The API docs exist only with operator mode on (NFR5.9).
DOCS_PATHS = ("/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json")
_EXACT = frozenset(p for p in OPERATOR_PATHS if "{" not in p)
_PREFIXES = tuple(p.split("{")[0] for p in OPERATOR_PATHS if "{" in p)

Outcome = Literal["missing", "invalid", "valid"]
ASGIApp = Callable[..., Awaitable[None]]  # plain types: starlette is not a declared dependency


class OperatorConfigError(RuntimeError):
    """A wrong operator configuration: start-up stops (BR1.1, BR1.2, NFR9.10)."""


@dataclass(frozen=True)
class OperatorSettings:
    """Operator mode and token. The token is left out of repr() and str() (NFR5.4)."""

    mode: str = "off"
    token: str | None = field(default=None, repr=False)

    @property
    def enabled(self) -> bool:
        return self.mode == "on"


def _refuse(variable: str, rule: str) -> OperatorConfigError:
    log.error("component=operator event=config_invalid variable=%s", variable)
    return OperatorConfigError(f"{variable} {rule}")


def load_operator_settings(env: Mapping[str, str] | None = None) -> OperatorSettings:
    """Read OPERATOR_MODE (default off) and OPERATOR_TOKEN; refuse a wrong configuration.

    The error names the variable and the rule, never the value (NFR5.2).
    """
    env = os.environ if env is None else env
    mode = (env.get("OPERATOR_MODE") or "off").strip().lower()
    if mode not in MODES:
        raise _refuse("OPERATOR_MODE", "must be 'on' or 'off' (unset means off).")
    token = (env.get("OPERATOR_TOKEN") or "").strip() or None
    if mode == "on" and (token is None or len(token) < MIN_TOKEN_LENGTH):
        raise _refuse(
            "OPERATOR_TOKEN",
            f"must be set to at least {MIN_TOKEN_LENGTH} characters when OPERATOR_MODE=on.",
        )
    return OperatorSettings(mode=mode, token=token)


def log_operator_mode(settings: OperatorSettings) -> None:
    """The one start-up line saying whether operator mode is on (NFR9.13)."""
    log.info("component=operator event=mode value=%s", settings.mode)


def docs_urls(settings: OperatorSettings) -> dict[str, str | None]:
    """FastAPI docs settings: the API docs are turned off with operator mode off (NFR5.19)."""
    if settings.enabled:
        return {"docs_url": "/docs", "redoc_url": "/redoc", "openapi_url": "/openapi.json"}
    return {"docs_url": None, "redoc_url": None, "openapi_url": None}


def active_settings() -> OperatorSettings:
    """The settings app.config loaded at start-up (tests patch app.config.OPERATOR)."""
    from app import config  # late import: app.config imports this module

    return config.OPERATOR


def is_operator_path(path: str) -> bool:
    """True for an operator route, with repeated and trailing slashes ignored."""
    path = re.sub("/{2,}", "/", path).rstrip("/") or "/"
    return path in _EXACT or path.startswith(_PREFIXES)


def check_credential(header: str | None, settings: OperatorSettings) -> Outcome:
    """`Authorization: Bearer <token>` -> missing, invalid or valid (BR2.2, NFR5.3, NFR5.16).

    The compare is hmac.compare_digest on UTF-8 bytes, also for a token of another length;
    a token that cannot be encoded is compared as empty bytes and is invalid.
    """
    scheme, _, sent = (header or "").strip().partition(" ")
    sent = sent.strip()
    if scheme.lower() != "bearer" or not sent:
        return "missing"
    try:
        sent_bytes = sent.encode("utf-8")
    except UnicodeEncodeError:
        sent_bytes = b""
    expected = (settings.token or "").encode("utf-8")
    matches = hmac.compare_digest(sent_bytes, expected)
    return "valid" if matches and settings.enabled and expected and sent_bytes else "invalid"


def _loggable(path: str) -> str:
    """The path with control characters escaped, so one request is one log line."""
    return path.encode("unicode_escape").decode("ascii")


async def require_operator(request: Request) -> None:
    """Route dependency: 401 unless the request carries the valid token (BR2.2, BR3.1).

    Mode off never reaches here through app.main (the middleware answers 404 first); if it
    does, the token is invalid, so the route still refuses.
    """
    path = _loggable(request.url.path)
    outcome = check_credential(request.headers.get("authorization"), active_settings())
    if outcome != "valid":
        log.warning("component=operator event=auth_failed path=%s reason=%s", path, outcome)
        raise HTTPException(401, OPERATOR_TOKEN_REQUIRED, headers={"WWW-Authenticate": "Bearer"})
    log.info("component=operator event=action path=%s", path)


class OperatorModeMiddleware:
    """With operator mode off, answer 404 for every operator path before routing (BR2.1)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if (
            scope["type"] == "http"
            and not active_settings().enabled
            and is_operator_path(scope["path"])
        ):
            await JSONResponse({"detail": "Not Found"}, status_code=404)(scope, receive, send)
            return
        await self.app(scope, receive, send)
