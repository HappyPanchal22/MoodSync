"""
app/services/user_service.py - User database operations.

Handles all database interactions for the User model.
Auth logic (hashing, tokens) lives in auth_service.py — not here.
This service only cares about reading and writing user rows.
"""

from uuid import UUID
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.models.models import User
from app.schemas.user import UserCreate
from app.services.auth_service import AuthService


class UserService:

    @staticmethod
    async def get_by_id(db: AsyncSession, user_id: UUID) -> Optional[User]:
        """Fetch a user by primary key."""
        result = await db.execute(select(User).where(User.id == user_id))
        return result.scalars().first()

    @staticmethod
    async def get_by_email(db: AsyncSession, email: str) -> Optional[User]:
        """Fetch a user by email. Used during login to look up the account."""
        result = await db.execute(
            select(User).where(User.email == email.lower())
        )
        return result.scalars().first()

    @staticmethod
    async def get_by_username(db: AsyncSession, username: str) -> Optional[User]:
        """Fetch a user by username. Used to check uniqueness on registration."""
        result = await db.execute(
            select(User).where(User.username == username.lower())
        )
        return result.scalars().first()

    @staticmethod
    async def create_user(db: AsyncSession, data: UserCreate) -> User:
        """
        Creates a new user from a validated UserCreate schema.

        The plain text password from the request is hashed here before
        the User object is created. It never touches the database as
        plain text.
        """
        user = User(
            email=data.email.lower(),
            username=data.username.lower(),
            hashed_password=AuthService.hash_password(data.password),
            display_name=data.display_name or data.username,
        )
        db.add(user)
        await db.commit()
        logger.info(f"New user registered: {user.username}")
        return user

    @staticmethod
    async def email_exists(db: AsyncSession, email: str) -> bool:
        """Returns True if an account with this email already exists."""
        return await UserService.get_by_email(db, email) is not None

    @staticmethod
    async def username_exists(db: AsyncSession, username: str) -> bool:
        """Returns True if this username is already taken."""
        return await UserService.get_by_username(db, username) is not None
