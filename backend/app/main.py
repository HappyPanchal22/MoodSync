"""
app/main.py - FastAPI Application Entry Point

Creates the FastAPI app, configures middleware, manages startup/shutdown,
and registers all API routers.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import redis.asyncio as aioredis
from loguru import logger
import time

from app.core.config import get_settings
from app.core.database import engine, Base
from app.api.routes import auth, listening, songs, users

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle management."""
    logger.info("Starting MoodSync API...")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created/verified.")

    app.state.redis = aioredis.from_url(
        settings.redis_url,
        encoding="utf-8",
        decode_responses=True,
    )
    try:
        await app.state.redis.ping()
        logger.info("Redis connected successfully.")
    except Exception as e:
        logger.error(f"Redis connection failed: {e}")

    logger.info("MoodSync API started successfully!")

    yield

    logger.info("Shutting down MoodSync API...")
    if hasattr(app.state, "redis"):
        await app.state.redis.close()
    await engine.dispose()
    logger.info("MoodSync API shut down cleanly.")


app = FastAPI(
    title=settings.app_name,
    description="Context-aware music recommendation engine",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
)

# Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """Logs every request with method, path, status code, and duration."""
    start_time = time.time()
    request_id = request.headers.get("X-Request-ID", str(time.time()))
    response = await call_next(request)
    duration_ms = (time.time() - start_time) * 1000
    logger.info(
        f"{request.method} {request.url.path} "
        f"→ {response.status_code} "
        f"({duration_ms:.1f}ms) "
        f"[{request_id}]"
    )
    response.headers["X-Process-Time-Ms"] = f"{duration_ms:.1f}"
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Returns a clean JSON error for any unhandled exception."""
    logger.exception(f"Unhandled error on {request.method} {request.url.path}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_server_error",
            "message": "An unexpected error occurred. Please try again later.",
        },
    )


# Routers
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(songs.router)
app.include_router(listening.router)


@app.get("/health", tags=["monitoring"])
async def health_check(request: Request):
    """Checks live connectivity to PostgreSQL and Redis."""
    health = {"status": "healthy", "services": {}}

    try:
        async with engine.begin() as conn:
            await conn.execute(__import__("sqlalchemy").text("SELECT 1"))
        health["services"]["database"] = "connected"
    except Exception as e:
        health["services"]["database"] = f"error: {str(e)}"
        health["status"] = "degraded"

    try:
        await request.app.state.redis.ping()
        health["services"]["redis"] = "connected"
    except Exception as e:
        health["services"]["redis"] = f"error: {str(e)}"
        health["status"] = "degraded"

    status_code = 200 if health["status"] == "healthy" else 503
    return JSONResponse(content=health, status_code=status_code)


@app.get("/", tags=["root"])
async def root():
    """Verify the API is running."""
    return {
        "app": settings.app_name,
        "version": "1.0.0",
        "docs": "/docs" if settings.debug else "disabled",
    }
