"""
app/api/routes/users.py - User profile endpoints.

GET /api/users/me — return the currently authenticated user's profile.
"""

from fastapi import APIRouter, Depends

from app.api.dependencies import get_current_user
from app.models.models import User
from app.schemas.user import UserResponse

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """
    Returns the profile of the currently authenticated user.

    The JWT is validated by get_current_user before this function
    runs. If the token is invalid or missing, FastAPI returns 401
    before this handler is ever called.
    """
    return current_user
