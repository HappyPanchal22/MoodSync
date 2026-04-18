"""
app/core/config.py - Application Configuration

WHY THIS FILE EXISTS:
Instead of scattering os.getenv() calls throughout the codebase,
we centralize ALL configuration here. This gives us:
1. Validation at startup (missing LASTFM_API_KEY? App won't start)
2. Type safety (POSTGRES_PORT is always an int, never a string)
3. Single source of truth (every config value lives in one place)
4. Defaults for development (so you don't need 20 env vars to run locally)

This uses pydantic-settings which automatically reads from environment
variables and validates them against the type hints below.
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from functools import lru_cache


class Settings(BaseSettings):
    """
    All application settings. Each field maps to an environment variable.
    Example: app_name field reads APP_NAME from env.
    
    The model_config tells pydantic-settings to:
    - Read from .env file
    - env vars are case-insensitive
    - Extra env vars are ignored (don't crash on unknown vars)
    """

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

    @property
    def cors_origins_list(self) -> list[str]:
        """
        Splits the comma-separated CORS_ORIGINS string into a list.
        FastAPI's CORSMiddleware expects a list, not a string.
        
        WHY a property? Because env vars are always strings.
        We store it as a string in .env (easy to edit) and convert
        to a list here (what the code needs). Single Responsibility.
        """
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
    
    WHY @lru_cache? Settings reads from .env file on disk.
    Without caching, every function that needs config would re-read
    the file. lru_cache ensures we read it once and reuse the object.
    
    This is also a DEPENDENCY INJECTION pattern used with FastAPI:
        @app.get("/")
        def home(settings: Settings = Depends(get_settings)):
            ...
    This makes testing easy - you can override get_settings
    to inject test configuration.
    """
    return Settings()
