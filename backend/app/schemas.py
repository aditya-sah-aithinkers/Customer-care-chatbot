"""Pydantic request and response schemas for the support-agent HTTP API."""

from typing import Literal

from pydantic import BaseModel


class ReadinessResponse(BaseModel):
    """Body of GET /health/ready, for both 200 (ready) and 503 (not ready)."""

    status: Literal["ready", "not_ready"]
    ready: bool
    database: Literal["up", "down"]
    servers: dict[str, Literal["up", "down"]]
    missing: list[str]


class CallRequest(BaseModel):
    server: str
    tool: str
    arguments: dict


class GatewayRequest(BaseModel):
    mode: str


class ChatStart(BaseModel):
    email: str


class ChatMessage(BaseModel):
    session_id: str
    message: str


SESSION_NOT_FOUND_MESSAGE = "This conversation has ended. Start a new one."
HISTORY_UNAVAILABLE_MESSAGE = "Chat history is unavailable right now. Try again shortly."


OPERATOR_TOKEN_REQUIRED = "Operator token required."  # the one 401 body (u5, BR2.2)


class OperatorStatus(BaseModel):
    """Body of GET /api/operator/status; `authorized` is left out when no token was sent."""

    enabled: bool
    authorized: bool | None = None


class SessionNotFoundDetail(BaseModel):
    """`detail` of the 404 from POST /api/chat/stream for an unknown, expired or mixed session."""

    code: Literal["SESSION_NOT_FOUND"] = "SESSION_NOT_FOUND"
    message: str = SESSION_NOT_FOUND_MESSAGE
