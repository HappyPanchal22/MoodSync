"""
app/api/routes/auth.py - Authentication endpoints with rate limiting.

POST /api/auth/register  — create account, return JWT
POST /api/auth/login     — verify credentials, return JWT
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import rate_limit_auth
from app.core.database import get_db
from app.schemas.user import LoginRequest, TokenResponse, UserCreate
from app.services.auth_service import AuthService
from app.services.user_service import UserService

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_auth)],
)
async def register(data: UserCreate, db: AsyncSession = Depends(get_db)):
    """
    Register a new user account.
    Rate limited to 10 requests per minute per IP.
    """
    if await UserService.email_exists(db, data.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    if await UserService.username_exists(db, data.username):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This username is already taken.",
        )

    user = await UserService.create_user(db, data)
    token = AuthService.create_access_token(str(user.id))
    return TokenResponse(access_token=token, user=user)


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit_auth)],
)
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    """
    Log in with email and password.
    Rate limited to 10 requests per minute per IP.
    Same error message for wrong email and wrong password — prevents
    user enumeration attacks.
    """
    invalid_credentials = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid email or password.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    user = await UserService.get_by_email(db, data.email)
    if not user:
        raise invalid_credentials

    if not AuthService.verify_password(data.password, user.hashed_password):
        raise invalid_credentials

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )

    token = AuthService.create_access_token(str(user.id))
    return TokenResponse(access_token=token, user=user)
