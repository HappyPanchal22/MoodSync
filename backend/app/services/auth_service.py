"""
app/services/auth_service.py - Password hashing and JWT token management.

Two responsibilities:
1. Password security  — hash on registration, verify on login
2. JWT lifecycle      — create tokens on login, decode on protected routes
"""

from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt

from app.core.config import get_settings

settings = get_settings()


class AuthService:

    # -------------------------------------------------------------------------
    # Password hashing
    # -------------------------------------------------------------------------

    @staticmethod
    def hash_password(plain_password: str) -> str:
        """
        Hashes a plain text password using bcrypt.
        Returns the hash as a UTF-8 string for storage in PostgreSQL.
        """
        salt = bcrypt.gensalt()
        hashed = bcrypt.hashpw(plain_password.encode("utf-8"), salt)
        return hashed.decode("utf-8")

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """
        Verifies a plain text password against a stored bcrypt hash.
        Returns True if they match, False otherwise.

        bcrypt.checkpw handles the salt extraction internally —
        the salt is embedded in the hash string itself.
        """
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )

    # -------------------------------------------------------------------------
    # JWT tokens
    # -------------------------------------------------------------------------

    @staticmethod
    def create_access_token(user_id: str) -> str:
        """
        Creates a signed JWT access token containing the user's ID.

        The token payload (claims):
          sub  — subject, the user's UUID as a string (standard JWT claim)
          exp  — expiry timestamp (standard JWT claim)
          iat  — issued-at timestamp (standard JWT claim)
        """
        now = datetime.now(timezone.utc)
        expire = now + timedelta(minutes=settings.jwt_access_token_expire_minutes)

        payload = {
            "sub": user_id,
            "exp": expire,
            "iat": now,
        }

        return jwt.encode(
            payload,
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )

    @staticmethod
    def decode_access_token(token: str) -> str | None:
        """
        Decodes and validates a JWT token.

        Returns the user_id (sub claim) if the token is valid and not expired.
        Returns None if the token is invalid, expired, or tampered with.
        """
        try:
            payload = jwt.decode(
                token,
                settings.jwt_secret_key,
                algorithms=[settings.jwt_algorithm],
            )
            user_id: str = payload.get("sub")
            return user_id if user_id else None
        except JWTError:
            return None
