"""
app/services/rate_limiter.py - Redis-Based Rate Limiting

Implements a fixed window rate limiter using Redis atomic operations.
Protects endpoints from abuse — brute force attacks, scrapers, and
runaway clients.
"""

from loguru import logger
from redis.asyncio import Redis

from app.core.config import get_settings

settings = get_settings()


class RateLimiter:

    def __init__(self, redis: Redis):
        self.redis = redis

    async def is_allowed(
        self,
        identifier: str,
        max_requests: int | None = None,
        window_seconds: int | None = None,
    ) -> tuple[bool, int, int]:
        """
        Checks if a request from this identifier is within rate limits.

        How it works (fixed window algorithm):
        1. Build a Redis key: "rate_limit:{identifier}"
        2. INCR the key atomically — if it doesn't exist, Redis creates it
           starting at 0, then increments to 1
        3. On first request (count == 1), set TTL so the window expires
        4. If count > max_requests, deny the request

        WHY atomic INCR matters: In a concurrent system, two requests
        could arrive simultaneously. Non-atomic read-then-write would
        create a race condition where both see count=0 and both set it
        to 1, effectively allowing double the rate. Redis INCR is atomic
        — it guarantees exactly one increment per call, no race conditions.

        Returns:
            (is_allowed, current_count, requests_remaining)
        """
        max_req = max_requests or settings.rate_limit_requests
        window = window_seconds or settings.rate_limit_window_seconds

        key = f"rate_limit:{identifier}"

        try:
            count = await self.redis.incr(key)

            if count == 1:
                await self.redis.expire(key, window)

            remaining = max(0, max_req - count)
            allowed = count <= max_req

            if not allowed:
                logger.warning(
                    f"Rate limit exceeded for '{identifier}': "
                    f"{count}/{max_req} requests in {window}s window"
                )

            return allowed, count, remaining

        except Exception as e:
            logger.error(f"Rate limiter error for '{identifier}': {e}")
            # Fail open: if Redis is unavailable, allow the request
            # rather than blocking all traffic. Log the error for alerting.
            return True, 0, max_req
