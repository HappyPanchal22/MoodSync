"""
app/core/config.py - Application Configuration

Centralizes all configuration. Every setting lives here — no scattered
os.getenv() calls throughout the codebase. Pydantic-settings reads from
environment variables and the .env file, validates types, and provides
defaults for local development.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):

    # --- Application ---
    app_name: str = "MoodSync"
    app_env: str = "development"
    debug: bool = True
    secret_key: str = "dev-secret-key-change-in-production"

    # --- PostgreSQL ---
    postgres_user: str = "moodsync"
    postgres_password: str = "moodsync_dev_password"
    postgres_db: str = "moodsync_db"
    postgres_host: str = "db"
    postgres_port: int = 5432
    database_url: str = "postgresql+asyncpg://moodsync:moodsync_dev_password@db:5432/moodsync_db"

    # --- Redis ---
    redis_host: str = "redis"
    redis_port: int = 6379
    redis_url: str = "redis://redis:6379/0"

    # --- Last.fm API ---
    lastfm_api_key: str = ""
    lastfm_shared_secret: str = ""
    lastfm_base_url: str = "http://ws.audioscrobbler.com/2.0/"

    # --- JWT Auth ---
    jwt_secret_key: str = "dev-jwt-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30

    # --- CORS ---
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # --- Rate Limiting ---
    rate_limit_requests: int = 60
    rate_limit_window_seconds: int = 60

    # --- Caching ---
    cache_ttl_seconds: int = 300

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",")]

    model_config = {
        "env_file": ".env",
        "case_sensitive": False,
        "extra": "ignore",
    }


@lru_cache()
def get_settings() -> Settings:
    """
    Returns a cached Settings instance.
    @lru_cache ensures the .env file is read exactly once at startup,
    not on every request.
    """
    return Settings()
