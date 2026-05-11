"""
app/api/routes/auth.py - Authentication endpoints.

POST /api/auth/register  — create a new account, return JWT
POST /api/auth/login     — verify credentials, return JWT
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.user import LoginRequest, TokenResponse, UserCreate
from app.services.auth_service import AuthService
from app.services.user_service import UserService

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(data: UserCreate, db: AsyncSession = Depends(get_db)):
    """
    Register a new user account.

    Validates uniqueness of email and username, creates the user with
    a hashed password, and returns a JWT so the client is immediately
    logged in after registration.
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


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    """
    Log in with email and password.

    Returns a JWT on success. Returns 401 on any failure — we use the
    same error message for wrong email and wrong password intentionally,
    to prevent user enumeration attacks.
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
