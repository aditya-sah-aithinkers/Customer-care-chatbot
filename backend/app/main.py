"""FastAPI application entrypoint for the support-agent backend API."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import admin, admin_demos, chat, db_viewer, health, operator, scenarios, tools
from app.config import (
    CORS_ORIGINS,
    OPERATOR,
    SERVE_STATIC,
    configure_logging,
    frontend_dist_dir,
)
from app.dependencies import agent_tools, get_llm, manager
from app.operator_auth import OperatorModeMiddleware, active_settings, docs_urls, log_operator_mode
from app.services.mcp_manager import warm_up_ollama

configure_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    log_operator_mode(active_settings())
    await manager.start()
    warm = asyncio.create_task(asyncio.to_thread(warm_up_ollama, get_llm, agent_tools))
    yield
    warm.cancel()
    await manager.shutdown()


app = FastAPI(
    title="Morrow Customer Care API",
    version="0.2.0",
    lifespan=lifespan,
    **docs_urls(OPERATOR),  # API docs only with operator mode on (u5, NFR5.9)
)

app.add_middleware(OperatorModeMiddleware)  # operator mode off: operator paths answer 404
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(chat.router)
app.include_router(operator.router)
app.include_router(db_viewer.router)
app.include_router(tools.router)
app.include_router(admin.router)
app.include_router(admin_demos.router)
app.include_router(scenarios.router)

if SERVE_STATIC and (dist_dir := frontend_dist_dir()) is not None:
    app.mount("/", StaticFiles(directory=dist_dir, html=True), name="static")
