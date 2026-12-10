"""
app/main.py – FastAPI application factory with all routes and middleware.
"""

from __future__ import annotations
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.api import agent_run, email_routes, health_routes, memory_routes, planner_routes
from app.utils.logger import get_logger

logger = get_logger("main")


# ── Application lifecycle ──────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown log hooks."""
    import asyncio

    logger.info("═══ Ultron Backend v%s starting ═══", settings.APP_VERSION)
    logger.info("Ollama URL  : %s", settings.OLLAMA_BASE_URL)
    logger.info("Default model: %s", settings.DEFAULT_MODEL)
    
    from app.system.diagnostics import run_startup_diagnostics
    await run_startup_diagnostics()

    # Agent runs + scheduled automations
    from app.api.agent_run import init_runs
    from app.services import scheduler
    await init_runs()
    scheduler_task = asyncio.create_task(scheduler.loop())

    yield

    # Cancel the background tasks on shutdown
    scheduler_task.cancel()
    logger.info("═══ Ultron Backend shutting down ═══")


# ── App instance ───────────────────────────────────────────────────
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Ultron – a personal AI agent: background agent runs with approvals, "
        "memory, email, calendar, tasks and automations."
    ),
    lifespan=lifespan,
)

# ── CORS ───────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Global exception handler ───────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled error on %s: %s", request.url, exc)
    return JSONResponse(
        status_code=500,
        content={"success": False, "error": "Internal server error", "detail": str(exc)},
    )

# ── Routers ────────────────────────────────────────────────────────
app.include_router(health_routes.router)
app.include_router(memory_routes.router)
app.include_router(agent_run.router)
app.include_router(email_routes.router)
app.include_router(planner_routes.router)


# ── Info ───────────────────────────────────────────────────────────
@app.get("/api/info")
async def info():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "status": "running",
    }


# ── Built UI (frontend/dist) served from here, so one process runs all of Ultron ──
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
_API_PREFIXES = ("api/", "memory/", "voice/", "whatsapp/", "ws/", "docs", "openapi.json", "redoc")

if _DIST.exists():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def spa(path: str):
        if path.startswith(_API_PREFIXES):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        file = (_DIST / path).resolve()
        inside = file.is_relative_to(_DIST.resolve())  # block ../ traversal out of dist
        return FileResponse(file if path and inside and file.is_file() else _DIST / "index.html")
