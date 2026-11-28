from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.database import engine
from app.config import get_settings
from app.api import announcements, devices, routes, websocket

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup
    import os
    os.makedirs(settings.media_dir, exist_ok=True)
    try:
        yield
    finally:
        await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Роуты ────────────────────────────────────────────────────────────────────

app.include_router(announcements.router, prefix=settings.api_prefix)
app.include_router(devices.router,       prefix=settings.api_prefix)
app.include_router(routes.router,        prefix=settings.api_prefix)
app.include_router(websocket.router,     prefix=settings.api_prefix)

# ── Медиафайлы ───────────────────────────────────────────────────────────────

app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")

# ── Health check ─────────────────────────────────────────────────────────────

@app.get("/health", tags=["system"])
async def health():
    return {"status": "ok", "version": settings.app_version}


# ── Глобальный обработчик ошибок ─────────────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "internal_error", "message": "Внутренняя ошибка сервера"}},
    )
