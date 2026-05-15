"""
app/services/cache_service.py - Redis Caching Layer

Wraps Redis operations for the application. Handles serialization,
key namespacing, and graceful degradation when Redis is unavailable.
"""

import json
from typing import Any, Optional

from loguru import logger
from redis.asyncio import Redis

from app.core.config import get_settings

settings = get_settings()

# Key prefixes keep different data types from colliding in Redis.
# All song-related keys start with "songs:", user keys with "user:", etc.
CACHE_PREFIX_SONGS = "songs:"
CACHE_PREFIX_USER = "user:"


class CacheService:

    def __init__(self, redis: Redis):
        self.redis = redis

    # -------------------------------------------------------------------------
    # Core get/set/delete
    # -------------------------------------------------------------------------

    async def get(self, key: str) -> Optional[Any]:
        """
        Retrieves a cached value by key.
        Returns None if the key doesn't exist or Redis is unavailable.
        Deserializes JSON back into a Python object.
        """
        try:
            value = await self.redis.get(key)
            if value is None:
                return None
            return json.loads(value)
        except Exception as e:
            logger.warning(f"Cache GET failed for key '{key}': {e}")
            return None

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """
        Stores a value in Redis with an optional TTL (time-to-live) in seconds.
        Serializes Python objects to JSON for storage.
        Returns True on success, False on failure.

        TTL is critical: without it, the cache grows forever and stale data
        is never evicted. Always set a TTL appropriate to how often the
        underlying data changes.
        """
        try:
            ttl = ttl or settings.cache_ttl_seconds
            serialized = json.dumps(value, default=str)
            await self.redis.setex(key, ttl, serialized)
            return True
        except Exception as e:
            logger.warning(f"Cache SET failed for key '{key}': {e}")
            return False

    async def delete(self, key: str) -> bool:
        """Removes a key from the cache. Used for cache invalidation."""
        try:
            await self.redis.delete(key)
            return True
        except Exception as e:
            logger.warning(f"Cache DELETE failed for key '{key}': {e}")
            return False

    async def delete_pattern(self, pattern: str) -> int:
        """
        Deletes all keys matching a pattern (e.g. 'songs:*' clears
        all song cache entries). Returns the count of deleted keys.

        Used when the underlying data changes and the entire cache
        namespace needs to be invalidated.
        """
        try:
            keys = await self.redis.keys(pattern)
            if keys:
                await self.redis.delete(*keys)
            return len(keys)
        except Exception as e:
            logger.warning(f"Cache DELETE PATTERN failed for '{pattern}': {e}")
            return 0

    # -------------------------------------------------------------------------
    # Song-specific cache helpers
    # -------------------------------------------------------------------------

    def song_list_key(self, limit: int, offset: int) -> str:
        """
        Generates a deterministic cache key for a paginated song list.
        Different limit/offset combinations get different cache entries.
        Example: "songs:list:20:0", "songs:list:20:20"
        """
        return f"{CACHE_PREFIX_SONGS}list:{limit}:{offset}"

    def song_detail_key(self, song_id: str) -> str:
        """Cache key for a single song by UUID."""
        return f"{CACHE_PREFIX_SONGS}detail:{song_id}"

    async def invalidate_song_cache(self) -> None:
        """
        Clears all song cache entries. Called after data ingestion
        or any operation that modifies the song catalog.
        """
        count = await self.delete_pattern(f"{CACHE_PREFIX_SONGS}*")
        logger.info(f"Invalidated {count} song cache entries.")
