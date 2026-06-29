"""
app/api/dependencies.py - Reusable FastAPI dependencies.

Dependencies are functions FastAPI calls automatically before a route
handler runs. They handle cross-cutting concerns like authentication
and rate limiting so individual routes stay clean and focused.
"""

from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.models import User
from app.services.auth_service import AuthService
from app.services.cache_service import CacheService
from app.services.rate_limiter import RateLimiter
from app.services.user_service import UserService

bearer_scheme = HTTPBearer()


def get_cache(request: Request) -> CacheService:
    """
    Dependency that provides a CacheService instance using the
    Redis connection stored on app.state during startup.
    """
    return CacheService(request.app.state.redis)


def get_rate_limiter(request: Request) -> RateLimiter:
    """
    Dependency that provides a RateLimiter instance using the
    shared Redis connection.
    """
    return RateLimiter(request.app.state.redis)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Validates the JWT and returns the authenticated User.
    Raises 401 if the token is invalid, expired, or the user doesn't exist.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    user_id = AuthService.decode_access_token(credentials.credentials)
    if not user_id:
        raise credentials_exception

    try:
        uid = UUID(user_id)
    except ValueError:
        raise credentials_exception

    user = await UserService.get_by_id(db, uid)
    if not user or not user.is_active:
        raise credentials_exception

    return user


async def rate_limit_auth(
    request: Request,
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> None:
    """
    Strict rate limit for auth endpoints (login, register).
    10 requests per minute per IP — prevents brute force attacks.

    Applied only to auth routes, not the entire API, because auth
    endpoints are the sensitive ones that need tighter protection.
    """
    client_ip = request.client.host
    allowed, count, remaining = await limiter.is_allowed(
        identifier=f"auth:{client_ip}",
        max_requests=10,
        window_seconds=60,
    )

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait before trying again.",
            headers={"Retry-After": "60"},
        )
