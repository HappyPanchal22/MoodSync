"""
app/worker/tasks.py - Background Task Definitions

Every function decorated with @celery_app.task becomes a background job
that FastAPI can dispatch without waiting for it to complete.

Three tasks for MoodSync:
1. process_listening_event  — record a song play, update taste profile
2. invalidate_song_cache    — clear Redis cache after catalog updates
3. update_user_taste_profile — recalculate user preferences (placeholder for Day 7 ML)
"""

import asyncio
import uuid
from datetime import datetime, timezone
from uuid import UUID

from loguru import logger

from app.worker.celery_app import celery_app


# ---------------------------------------------------------------------------
# Task 1 — Process Listening Event
# ---------------------------------------------------------------------------

@celery_app.task(
    bind=True,
    name="tasks.process_listening_event",
    max_retries=3,
    default_retry_delay=5,
)
def process_listening_event(self, user_id: str, song_id: str, context: dict):
    """
    Records that a user listened to a song and triggers taste profile update.

    Called by FastAPI when a user plays a song. Runs in background so the
    "play song" API response is instant — the user doesn't wait for DB writes.

    bind=True gives us access to `self` (the task instance) so we can
    call self.retry() if something fails.

    Args:
        user_id: UUID string of the user
        song_id: UUID string of the song
        context: dict with mood, source, timestamp etc.
    """
    try:
        logger.info(f"Processing listening event: user={user_id}, song={song_id}")

        # Import here to avoid circular imports and to keep the worker
        # process lean — only import DB dependencies when task actually runs
        from sqlalchemy import create_engine, text
        from app.core.config import get_settings

        settings = get_settings()

        # Use synchronous SQLAlchemy here — Celery workers are synchronous
        # processes. FastAPI uses async, but Celery tasks run in their own
        # thread pool without an event loop.
        sync_db_url = settings.database_url.replace(
            "postgresql+asyncpg", "postgresql+psycopg2"
        )
        engine = create_engine(sync_db_url)

        with engine.connect() as conn:
            conn.execute(
                text("""
                    INSERT INTO listening_history
                        (id, user_id, song_id, listened_at, mood_label, mood_input)
                    VALUES
                        (:id, :user_id, :song_id, :listened_at, :mood_label, :mood_input)
                """),
                {
                    "id": str(uuid.uuid4()),
                    "user_id": user_id,
                    "song_id": song_id,
                    "listened_at": datetime.now(timezone.utc),
                    "mood_label": context.get("mood", "unknown"),
                    "mood_input": context.get("source", "recommendation"),
                }
            )
            conn.commit()

        logger.info(f"Listening event recorded: user={user_id}, song={song_id}")

        # Chain: after recording, update taste profile
        update_user_taste_profile.delay(user_id)

        return {"status": "success", "user_id": user_id, "song_id": song_id}

    except Exception as exc:
        logger.error(f"Failed to process listening event: {exc}")
        # Retry with exponential backoff: 5s, 10s, 20s
        raise self.retry(exc=exc, countdown=5 * (2 ** self.request.retries))


# ---------------------------------------------------------------------------
# Task 2 — Invalidate Song Cache
# ---------------------------------------------------------------------------

@celery_app.task(
    name="tasks.invalidate_song_cache",
    max_retries=3,
)
def invalidate_song_cache():
    """
    Clears all song-related Redis cache entries.

    Called after the ingestion pipeline runs and updates the song catalog.
    Without this, the API would serve stale cached data for up to 5 minutes
    after new songs are added.

    This is cache invalidation — one of the two hard problems in computer
    science (the other being naming things and off-by-one errors).
    """
    try:
        import redis as redis_sync
        from app.core.config import get_settings

        settings = get_settings()

        r = redis_sync.from_url(settings.redis_url)
        keys = r.keys("songs:*")

        if keys:
            r.delete(*keys)
            logger.info(f"Invalidated {len(keys)} song cache entries.")
        else:
            logger.info("No song cache entries to invalidate.")

        return {"status": "success", "keys_deleted": len(keys)}

    except Exception as exc:
        logger.error(f"Cache invalidation failed: {exc}")
        raise


# ---------------------------------------------------------------------------
# Task 3 — Update User Taste Profile
# ---------------------------------------------------------------------------

@celery_app.task(
    name="tasks.update_user_taste_profile",
    max_retries=3,
    default_retry_delay=10,
)
def update_user_taste_profile(user_id: str):
    """
    Recalculates a user's taste profile based on their listening history.

    This is a placeholder for the Day 7 ML implementation. Currently it
    logs and returns success. In Day 7, this will:
    1. Fetch last N songs the user listened to (sliding window)
    2. Average their audio feature vectors (tempo, energy, valence)
    3. Store the resulting taste vector for FAISS similarity search

    Separated from process_listening_event because taste profile updates
    are expensive and we want to batch them — no need to recalculate after
    every single song play.
    """
    try:
        logger.info(f"Updating taste profile for user={user_id}")

        # Day 7 ML implementation will go here:
        # from app.ml.taste_tracker import TasteTracker
        # tracker = TasteTracker()
        # tracker.update(user_id)

        logger.info(f"Taste profile updated for user={user_id} (placeholder)")
        return {"status": "success", "user_id": user_id}

    except Exception as exc:
        logger.error(f"Taste profile update failed for user={user_id}: {exc}")
        raise