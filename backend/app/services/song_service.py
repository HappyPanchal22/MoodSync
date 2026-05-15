"""
app/services/song_service.py - Song Business Logic

Handles all database operations for songs. Sits between the API layer
and the database models. Source-agnostic: accepts normalized song dicts
from Last.fm, FMA, MusicBrainz, or any future data source.
"""

from typing import Optional
from uuid import UUID

from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.models.models import Song, SongFeatures


class SongService:
    """
    Song CRUD operations and catalog management.

    All methods accept an AsyncSession as a parameter so the caller
    controls the session lifecycle. This makes the service independently
    testable — pass a test session in tests, the real session in production.
    """

    @staticmethod
    async def find_by_artist_and_title(
        db: AsyncSession, artist: str, title: str
    ) -> Optional[Song]:
        """
        Look up a song by artist + title using the composite index.
        Case-insensitive to handle inconsistent casing from external APIs.
        """
        result = await db.execute(
            select(Song).where(
                func.lower(Song.artist) == artist.lower(),
                func.lower(Song.title) == title.lower(),
            )
        )
        return result.scalars().first()

    @staticmethod
    async def upsert_song(
        db: AsyncSession, song_data: dict
    ) -> Optional[Song]:
        """
        Insert a new song or update an existing one.

        Deduplicates on (artist, title). On conflict, merges tags from
        all sources and fills in missing fields without overwriting
        existing data. Popularity score is always updated to the latest value.

        Returns None if title or artist is missing.
        """
        title = song_data.get("title", "").strip()
        artist = song_data.get("artist", "").strip()

        if not title or not artist:
            logger.warning(f"Skipping song with missing title or artist: {song_data}")
            return None

        existing = await SongService.find_by_artist_and_title(db, artist, title)

        if existing:
            updated = False

            # Merge tags from all sources, preserving insertion order
            new_tags = song_data.get("tags", [])
            if new_tags:
                current_tags = existing.tags or []
                merged = list(dict.fromkeys(current_tags + new_tags))
                if merged != current_tags:
                    existing.tags = merged
                    updated = True

            # Fill in missing fields; never overwrite existing data
            if song_data.get("album") and not existing.album:
                existing.album = song_data["album"]
                updated = True

            if song_data.get("duration_seconds") and not existing.duration_seconds:
                existing.duration_seconds = song_data["duration_seconds"]
                updated = True

            if song_data.get("musicbrainz_id") and not existing.musicbrainz_id:
                existing.musicbrainz_id = song_data["musicbrainz_id"]
                updated = True

            if song_data.get("lastfm_url") and not existing.lastfm_url:
                existing.lastfm_url = song_data["lastfm_url"]
                updated = True

            # Popularity score always reflects the most recent playcount
            playcount = song_data.get("playcount", 0)
            if playcount and playcount > (existing.popularity_score or 0):
                existing.popularity_score = float(playcount)
                updated = True

            if updated:
                logger.debug(f"Updated existing song: {artist} - {title}")

            return existing

        else:
            song = Song(
                title=title,
                artist=artist,
                album=song_data.get("album"),
                lastfm_url=song_data.get("url") or song_data.get("lastfm_url"),
                musicbrainz_id=song_data.get("musicbrainz_id"),
                genre=song_data.get("genre"),
                tags=song_data.get("tags", []) or [],
                duration_seconds=song_data.get("duration_seconds"),
                popularity_score=float(song_data.get("playcount", 0)),
            )
            db.add(song)
            logger.debug(f"Added new song: {artist} - {title}")
            return song

    @staticmethod
    async def get_song_count(db: AsyncSession) -> int:
        """Returns total number of songs in the database."""
        result = await db.execute(select(func.count(Song.id)))
        return result.scalar()

    @staticmethod
    async def get_songs_needing_enrichment(
        db: AsyncSession, limit: int = 100
    ) -> list[Song]:
        """
        Returns songs seeded in Phase 1/2 that still need Phase 3 enrichment.

        Filters on album and duration_seconds being NULL — the actual fields
        Phase 3 provides. Tags are NOT used as the filter condition because
        Phase 2 sets tags on every song it seeds, making tags an unreliable
        indicator of enrichment status.
        """
        result = await db.execute(
            select(Song)
            .where(
                or_(
                    Song.album == None,            # noqa: E711
                    Song.duration_seconds == None  # noqa: E711
                )
            )
            .limit(limit)
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_all_songs(
        db: AsyncSession, limit: int = 100, offset: int = 0
    ) -> list[Song]:
        """Paginated fetch of all songs, ordered by popularity descending."""
        result = await db.execute(
            select(Song)
            .order_by(Song.popularity_score.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_by_id(db: AsyncSession, song_id: UUID) -> Optional[Song]:
        """Fetch a single song by its UUID primary key."""
        result = await db.execute(select(Song).where(Song.id == song_id))
        return result.scalars().first()
