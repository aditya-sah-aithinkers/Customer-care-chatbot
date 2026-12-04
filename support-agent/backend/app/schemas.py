"""Pydantic request schemas for the support-agent HTTP API."""
from pydantic import BaseModel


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
