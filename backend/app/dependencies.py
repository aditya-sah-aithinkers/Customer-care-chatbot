"""Shared application dependencies and singletons."""

import asyncio

import psycopg
from psycopg.rows import dict_row

from agent.llm import LLM
from agent.mcp_tools import McpTools
from app.config import DATABASE_URL, MAX_CHAT_SESSIONS
from app.services.mcp_manager import McpManager
from app.services.session_store import SessionStore

agent_tools = McpTools()
manager = McpManager(agent_tools)
session_store = SessionStore(max_sessions=MAX_CHAT_SESSIONS)

reset_lock = asyncio.Lock()
RESETTING = "The demo data is being reset. Try again in a few seconds."

_llm: LLM | None = None


def db_connect():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def get_llm() -> LLM:
    global _llm
    if _llm is None:
        _llm = LLM()
    return _llm
