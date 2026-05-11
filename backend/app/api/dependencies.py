"""
app/api/dependencies.py - Reusable FastAPI dependencies.

Dependencies are functions FastAPI calls automatically before a route
handler runs. They handle cross-cutting concerns like authentication
so individual routes stay clean and focused.
"""

from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.models import User
from app.services.auth_service import AuthService
from app.services.user_service import UserService

bearer_scheme = HTTPBearer()
# HTTPBearer extracts the token from the Authorization header.
# Expected format: Authorization: Bearer <token>
# FastAPI automatically returns 403 if the header is missing.


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Dependency that extracts and validates the JWT from the request,
    then returns the authenticated User object.

    Usage in a protected route:
        @router.get("/me")
        async def get_me(current_user: User = Depends(get_current_user)):
            return current_user

    Raises 401 if the token is missing, invalid, expired, or the user
    no longer exists in the database.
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
