"""
app/core/database.py - Database Connection & Session Management

This file sets up two critical things:
1. The ENGINE - the actual connection pool to PostgreSQL
2. The SESSION FACTORY - creates individual database sessions for each request

WHY ASYNC?
A regular (synchronous) database call blocks the entire thread while waiting
for PostgreSQL to respond. If you have 100 users making requests simultaneously,
you need 100 threads - expensive.

With async, when one request is waiting for a DB response, Python's event loop
switches to handle another request. One thread can handle hundreds of concurrent
requests. This is why FastAPI + asyncpg is a powerful combination.

INTERVIEW EXPLANATION:
"I used SQLAlchemy's async engine with asyncpg for non-blocking database I/O.
Each API request gets its own session from a session factory, and the session
is automatically closed after the request completes using an async context
manager. The connection pool (pool_size=20, max_overflow=10) allows up to
30 concurrent database connections, preventing connection exhaustion under load."
"""

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

settings = get_settings()

# Create the async engine (connection pool to PostgreSQL)
engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    # echo=True logs every SQL query to the console.
    # Incredibly useful for debugging ("why is this endpoint slow?" →
    # check the SQL it generates). Disabled in production.
    pool_size=20,
    # Pool of 20 persistent connections to PostgreSQL.
    # Instead of opening a new TCP connection for every query (slow),
    # we reuse connections from this pool. Like having 20 phone lines
    # to the database - requests pick up an available line.
    max_overflow=10,
    # If all 20 connections are busy, allow up to 10 more temporary ones.
    # These "overflow" connections are closed when no longer needed.
    # Total max = pool_size + max_overflow = 30 concurrent queries.
    pool_pre_ping=True,
    # Before giving a connection to a request, send a quick "ping" to
    # PostgreSQL to make sure the connection is still alive. If the DB
    # restarted and broke some connections, this detects it and creates
    # new ones instead of giving your code a dead connection.
    # Small overhead (~1ms) but prevents mysterious "connection reset" errors.
)

# Session factory - creates new database sessions
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    # expire_on_commit=False: After committing a transaction, SQLAlchemy
    # normally "expires" all loaded objects, meaning the next time you
    # access user.name, it re-queries the DB. With async, this would
    # require another await - annoying and unnecessary when you just
    # want to return the object you just saved. This is the standard
    # pattern for async SQLAlchemy.
)


class Base(DeclarativeBase):
    """
    Base class for all SQLAlchemy models.
    Every model (User, Song, ListeningHistory) inherits from this.
    It provides the mapping between Python classes and database tables.
    
    Think of it like: Java's Object class, but for database models.
    """
    pass


async def get_db() -> AsyncSession:
    """
    Dependency injection function for FastAPI routes.
    
    Usage in a route:
        @app.get("/users")
        async def get_users(db: AsyncSession = Depends(get_db)):
            result = await db.execute(select(User))
            return result.scalars().all()
    
    The "async with" block is a CONTEXT MANAGER. It guarantees:
    - A fresh session is created for each request
    - The session is ALWAYS closed after the request, even if an error occurs
    - No database connection leaks (a common production bug)
    
    This pattern is called "session-per-request" and is the recommended
    approach for web applications.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
