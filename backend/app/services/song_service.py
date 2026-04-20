"""
app/services/song_service.py - Song Business Logic

This service handles all database operations related to songs.
It sits between the API layer and the database models.

KEY PRINCIPLE: The song service doesn't know about Last.fm or HTTP.
It receives normalized song data (plain dicts) and saves them to
PostgreSQL. This means we can use the SAME service to ingest data
from Last.fm, FMA, MusicBrainz, or any future source.

DEDUPLICATION STRATEGY:
Songs can come from multiple sources (top charts + multiple tags).
"Bohemian Rhapsody" might appear in "rock", "classic", and "epic" tags.
We deduplicate using (artist, title) as a composite unique identifier.
Before inserting, we check if the song already exists and UPDATE
instead of INSERT if it does. This is called "upsert" logic.

INTERVIEW EXPLANATION:
"The song service implements upsert logic using a composite key of
(artist, title) for deduplication. When the same song arrives from
multiple data sources, we merge the metadata — for example, combining
tags from different sources into a unified tag list. This handles
the progressive enrichment pattern where data arrives incrementally."
"""

from typing import Optional
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.models.models import Song, SongFeatures


class SongService:
    """
    Manages song CRUD operations and catalog building.
    
    All methods take an AsyncSession as parameter (dependency injection).
    The session is created and managed by the route/script that calls us.
    This keeps the service testable - in tests, we pass a test session.
    """

    @staticmethod
    async def find_by_artist_and_title(
        db: AsyncSession, artist: str, title: str
    ) -> Optional[Song]:
        """
        Look up a song by artist + title combination.
        
        Uses the composite index ix_songs_artist_title we defined
        in models.py, so this query is fast even with millions of songs.
        
        We use func.lower() for case-insensitive matching because
        Last.fm returns inconsistent casing: "the beatles" vs "The Beatles".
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
    ) -> Song:
        """
        Insert a new song or update an existing one.
        
        This is the CORE ingestion method. It handles:
        1. Check if song already exists (by artist + title)
        2. If exists → update with new data (merge tags, update playcount)
        3. If new → create and insert
        
        WHY NOT use PostgreSQL's ON CONFLICT (native upsert)?
        Because our merge logic is complex — we need to COMBINE tags
        from different sources, not just overwrite. Python-side upsert
        gives us that control. For simple overwrites, ON CONFLICT is better.
        
        Parameters:
            db: Database session
            song_data: Normalized song dict with keys:
                title, artist, album, tags, duration_seconds,
                playcount, listeners, url, musicbrainz_id
                
        Returns:
            The created or updated Song object
        """
        title = song_data.get("title", "").strip()
        artist = song_data.get("artist", "").strip()

        if not title or not artist:
            logger.warning(f"Skipping song with missing title or artist: {song_data}")
            return None

        # Check for existing song
        existing = await SongService.find_by_artist_and_title(db, artist, title)

        if existing:
            # UPDATE existing song — merge new data
            updated = False

            # Merge tags (combine from multiple sources, remove duplicates)
            new_tags = song_data.get("tags", [])
            if new_tags:
                current_tags = existing.tags or []
                # Combine and deduplicate, preserving order
                merged = list(dict.fromkeys(current_tags + new_tags))
                if merged != current_tags:
                    existing.tags = merged
                    updated = True

            # Update fields only if new data is non-empty and different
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

            # Always update playcount/popularity to latest value
            playcount = song_data.get("playcount", 0)
            if playcount and playcount > (existing.popularity_score or 0):
                existing.popularity_score = float(playcount)
                updated = True

            if updated:
                logger.debug(f"Updated existing song: {artist} - {title}")

            return existing
        else:
            # CREATE new song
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
    async def get_songs_without_details(
        db: AsyncSession, limit: int = 100
    ) -> list[Song]:
        """
        Find songs that were seeded but haven't been enriched yet.
        
        These are songs from chart/tag endpoints that only have
        basic info (title, artist). We need to call track.getInfo
        to get their full metadata (album, duration, tags, mbid).
        
        WHY this method exists: Progressive enrichment.
        Step 1: Seed catalog quickly from charts/tags (fast, bulk)
        Step 2: Enrich each song with detailed info (slow, per-track)
        This two-step approach means the system is useful faster.
        """
        result = await db.execute(
            select(Song)
            .where(Song.tags == None)  # noqa: E711 (SQLAlchemy requires == None)
            .limit(limit)
        )
        # noqa comment: Python normally uses "is None", but SQLAlchemy
        # overloads == to generate "WHERE tags IS NULL" in SQL.
        # Using "is None" would compare Python object identity, not generate SQL.
        return list(result.scalars().all())

    @staticmethod
    async def get_all_songs(
        db: AsyncSession, limit: int = 100, offset: int = 0
    ) -> list[Song]:
        """
        Paginated fetch of all songs.
        
        WHY pagination? If we have 10,000 songs and load them all at once,
        we consume massive memory. Pagination (limit + offset) lets us
        process them in manageable chunks. This is how Google handles
        large dataset queries internally.
        """
        result = await db.execute(
            select(Song)
            .order_by(Song.popularity_score.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())
