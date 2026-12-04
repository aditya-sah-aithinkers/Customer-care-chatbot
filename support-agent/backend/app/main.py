"""FastAPI application entrypoint for the support-agent backend API."""
import asyncio
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import admin, chat, db_viewer, health, tools
from app.config import BACKEND_ROOT, CORS_ORIGINS, REPO_ROOT, SERVE_STATIC
from app.dependencies import agent_tools, get_llm, manager
from app.services.mcp_manager import warm_up_ollama

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await manager.start()
    warm = asyncio.create_task(asyncio.to_thread(warm_up_ollama, get_llm, agent_tools))
    yield
    warm.cancel()
    await manager.shutdown()


app = FastAPI(
    title="Morrow Customer Care API",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(chat.router)
app.include_router(db_viewer.router)
app.include_router(tools.router)
app.include_router(admin.router)

if SERVE_STATIC:
    dist_dir = REPO_ROOT / "frontend" / "dist"
    if dist_dir.is_dir():
        app.mount("/", StaticFiles(directory=dist_dir, html=True), name="static")
