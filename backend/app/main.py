"""
app/main.py - FastAPI Application Entry Point

This is where everything comes together. Think of it as the "main()" 
function of a Java program, but for a web server.

When you run: uvicorn app.main:app
                              ^^^
                              This is the "app" object defined below.

This file does four things:
1. Creates the FastAPI application instance
2. Configures middleware (CORS, logging, error handling)
3. Sets up startup/shutdown events (DB connection, Redis connection)
4. Registers API route handlers (coming in Day 3-4)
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


settings = get_settings()


# ============================================
# Application Lifespan (startup + shutdown)
# ============================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Runs code on application startup and shutdown.
    
    STARTUP: Create database tables, connect to Redis, load ML models.
    SHUTDOWN: Close connections cleanly (no dangling connections).
    
    WHY a context manager? The code before "yield" runs on startup,
    and the code after "yield" runs on shutdown. Python guarantees
    the shutdown code runs even if the app crashes. This prevents
    resource leaks (connections that stay open forever).
    
    Interview: "I used FastAPI's lifespan context manager for deterministic
    resource management. Database tables are created on startup using
    SQLAlchemy's create_all, and all connections are properly closed on
    shutdown to prevent resource leaks."
    """
    # --- STARTUP ---
    logger.info("Starting MoodSync API...")

    # Create all database tables (if they don't exist yet)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created/verified.")
    # NOTE: In production, you'd use Alembic migrations instead of create_all.
    # create_all is fine for dev - it creates missing tables but WON'T
    # modify existing ones (can't add a column to an existing table).
    # Alembic handles that. We'll add it in Day 9.

    # Connect to Redis
    app.state.redis = aioredis.from_url(
        settings.redis_url,
        encoding="utf-8",
        decode_responses=True,
    )
    # decode_responses=True: Redis stores everything as bytes.
    # This flag auto-decodes to Python strings, so we don't need
    # .decode('utf-8') everywhere.
    
    try:
        await app.state.redis.ping()
        logger.info("Redis connected successfully.")
    except Exception as e:
        logger.error(f"Redis connection failed: {e}")
        # We don't crash here - the app can work without Redis
        # (just slower, no caching). This is "graceful degradation".

    logger.info("MoodSync API started successfully!")
    
    yield  # App is running, handling requests
    
    # --- SHUTDOWN ---
    logger.info("Shutting down MoodSync API...")
    
    # Close Redis connection
    if hasattr(app.state, "redis"):
        await app.state.redis.close()
        logger.info("Redis connection closed.")
    
    # Dispose database engine (closes all pooled connections)
    await engine.dispose()
    logger.info("Database connections closed.")
    
    logger.info("MoodSync API shut down cleanly.")


# ============================================
# Create the FastAPI application
# ============================================

app = FastAPI(
    title=settings.app_name,
    description="Context-aware music recommendation engine",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    # docs_url and redoc_url: FastAPI auto-generates interactive API docs.
    # /docs = Swagger UI, /redoc = ReDoc. Disabled in production
    # (debug=False) because you don't want to expose your API structure
    # to the public. In dev, these are invaluable for testing.
)


# ============================================
# Middleware
# ============================================

# CORS (Cross-Origin Resource Sharing)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# WHY CORS? Your React frontend runs on localhost:3000.
# Your API runs on localhost:8000. These are different "origins"
# (different ports = different origin). Browsers block cross-origin
# requests by default (security feature). CORS headers tell the browser
# "it's okay, localhost:3000 is allowed to call my API."
# Without this, your frontend gets a CORS error and can't fetch data.


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """
    Logs every incoming request with timing information.
    
    This middleware wraps EVERY request. It:
    1. Records the start time
    2. Passes the request to the actual route handler
    3. Records the end time
    4. Logs the request method, path, status code, and duration
    
    WHY? In production, this is how you detect slow endpoints.
    "GET /api/recommendations took 2.3s" → investigate why.
    
    Interview: "I implemented request logging middleware that tracks
    latency for every endpoint. This gave us visibility into P50/P95
    response times and helped identify performance bottlenecks."
    """
    start_time = time.time()
    
    # Add request ID for tracing (useful when debugging across services)
    request_id = request.headers.get("X-Request-ID", str(time.time()))
    
    response = await call_next(request)
    
    duration_ms = (time.time() - start_time) * 1000
    
    logger.info(
        f"{request.method} {request.url.path} "
        f"→ {response.status_code} "
        f"({duration_ms:.1f}ms) "
        f"[{request_id}]"
    )
    
    # Add timing header to response (client can see server processing time)
    response.headers["X-Process-Time-Ms"] = f"{duration_ms:.1f}"
    
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    Catches ANY unhandled exception and returns a clean JSON error.
    
    Without this, an unhandled exception returns an ugly HTML error page
    or crashes the server. This ensures the client ALWAYS gets a
    structured JSON response, even when something goes wrong.
    
    In production, you'd also send this to an error tracking service
    like Sentry or Google Cloud Error Reporting.
    """
    logger.exception(f"Unhandled error on {request.method} {request.url.path}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_server_error",
            "message": "An unexpected error occurred. Please try again later.",
            # Don't expose the actual error message to clients (security).
            # Log it server-side for debugging.
        },
    )


# ============================================
# Health Check Endpoint
# ============================================

@app.get("/health", tags=["monitoring"])
async def health_check(request: Request):
    """
    Health check endpoint used by Docker, load balancers, and monitoring.
    
    Returns the status of each dependency (DB, Redis).
    If everything is healthy → 200. If something is down → 503.
    
    WHY? Google Cloud Run (and Kubernetes) ping this endpoint to know
    if the container is healthy. If it returns non-200, the platform
    restarts the container or stops routing traffic to it.
    
    This is not just "return 200 OK". A proper health check verifies
    actual connectivity to dependencies. A server that's running but
    can't reach its database is NOT healthy.
    """
    health = {"status": "healthy", "services": {}}

    # Check PostgreSQL
    try:
        async with engine.begin() as conn:
            await conn.execute(
                # sqlalchemy.text is imported inline to avoid circular imports
                __import__("sqlalchemy").text("SELECT 1")
            )
        health["services"]["database"] = "connected"
    except Exception as e:
        health["services"]["database"] = f"error: {str(e)}"
        health["status"] = "degraded"

    # Check Redis
    try:
        await request.app.state.redis.ping()
        health["services"]["redis"] = "connected"
    except Exception as e:
        health["services"]["redis"] = f"error: {str(e)}"
        health["status"] = "degraded"

    status_code = 200 if health["status"] == "healthy" else 503
    return JSONResponse(content=health, status_code=status_code)


# ============================================
# Root endpoint
# ============================================

@app.get("/", tags=["root"])
async def root():
    """Simple root endpoint to verify the API is running."""
    return {
        "app": settings.app_name,
        "version": "1.0.0",
        "docs": "/docs" if settings.debug else "disabled",
    }
