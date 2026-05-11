"""
app/schemas/user.py - Pydantic schemas for User API input/output.

Security rule enforced here: hashed_password NEVER appears in any
response schema. The separation between UserCreate (input) and
UserResponse (output) is what enforces this at the type level.
"""

from uuid import UUID
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, field_validator


class UserCreate(BaseModel):
    """
    Schema for user registration requests.

    This is what the client sends to POST /api/auth/register.
    Contains plain text password — we hash it in the service layer
    before it ever touches the database.
    """
    email: EmailStr
    username: str
    password: str
    display_name: Optional[str] = None

    @field_validator("username")
    @classmethod
    def username_valid(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 3:
            raise ValueError("Username must be at least 3 characters.")
        if len(v) > 50:
            raise ValueError("Username must be 50 characters or fewer.")
        if not v.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Username may only contain letters, numbers, hyphens, and underscores.")
        return v.lower()

    @field_validator("password")
    @classmethod
    def password_valid(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters.")
        return v


class UserResponse(BaseModel):
    """
    Schema for user data returned by the API.

    Critically, this schema has NO password field of any kind.
    Even if a bug somehow attached hashed_password to the ORM object,
    Pydantic would not include it in the response because it is not
    defined here. This is defense in depth.
    """
    id: UUID
    email: EmailStr
    username: str
    display_name: Optional[str] = None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class LoginRequest(BaseModel):
    """Schema for login requests (POST /api/auth/login)."""
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    """Schema for the JWT token returned after successful login or register."""
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
