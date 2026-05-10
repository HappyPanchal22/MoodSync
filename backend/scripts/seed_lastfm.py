"""
backend/scripts/seed_lastfm.py - Last.fm Data Ingestion Pipeline

Populates the MoodSync database with songs from Last.fm in three phases:

  Phase 1 — Chart seeding: top 200 globally popular tracks
  Phase 2 — Tag seeding: top 30 tracks per mood tag for catalog diversity
  Phase 3 — Enrichment: full track metadata (album, duration, mbid) per song

HOW TO RUN:
  docker compose exec api python -m scripts.seed_lastfm

The pipeline is idempotent — safe to re-run without creating duplicates.
"""

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from loguru import logger

from app.core.config import get_settings
from app.services.lastfm_service import LastFMService
from app.services.song_service import SongService
from app.core.database import Base

settings = get_settings()

MOOD_TAGS = [
    # High energy
    "energetic", "workout", "party", "upbeat",
    # Low energy
    "chill", "relax", "ambient", "sleep",
    # Positive valence
    "happy", "feel good", "summer",
    # Negative valence
    "sad", "melancholy", "heartbreak",
    # Focus/productivity
    "focus", "study", "instrumental",
    # Genre-mood hybrids
    "indie", "electronic", "jazz", "classical",
    "hip-hop", "rock", "rnb", "folk",
]

BATCH_SIZE = 50


async def create_db_engine():
    """
    Create a standalone database engine for script use.
    Scripts manage their own engine lifecycle independently of the FastAPI app.
    """
    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return engine


async def phase1_chart_seeding(
    lastfm: LastFMService, session_factory: async_sessionmaker
):
    """
    Phase 1: Seed the database with globally popular tracks.
    Fetches 4 pages × 50 tracks = 200 chart songs.
    """
    logger.info("=" * 60)
    logger.info("PHASE 1: Seeding from global charts...")
    logger.info("=" * 60)

    total_added = 0

    for page in range(1, 5):
        logger.info(f"Fetching chart page {page}/4...")
        tracks = await lastfm.get_top_tracks(limit=50, page=page)

        if not tracks:
            logger.warning(f"No tracks returned for page {page}")
            continue

        async with session_factory() as db:
            for track in tracks:
                song = await SongService.upsert_song(db, {
                    "title": track["title"],
                    "artist": track["artist"],
                    "url": track.get("url"),
                    "playcount": track.get("playcount", 0),
                })
                if song:
                    total_added += 1

            await db.commit()
            logger.info(f"Page {page} done. Running total: {total_added} songs")

    logger.info(f"Phase 1 complete: {total_added} songs from charts")
    return total_added


async def phase2_tag_seeding(
    lastfm: LastFMService, session_factory: async_sessionmaker
):
    """
    Phase 2: Seed tracks for each mood tag to build catalog diversity.
    Ensures the recommendation engine can serve any emotional context.
    """
    logger.info("=" * 60)
    logger.info("PHASE 2: Seeding from mood tags...")
    logger.info("=" * 60)

    total_added = 0

    for tag in MOOD_TAGS:
        logger.info(f"Fetching tracks for tag: '{tag}'...")
        tracks = await lastfm.get_tracks_by_tag(tag, limit=30)

        if not tracks:
            logger.warning(f"No tracks for tag '{tag}', skipping")
            continue

        async with session_factory() as db:
            for track in tracks:
                song = await SongService.upsert_song(db, {
                    "title": track["title"],
                    "artist": track["artist"],
                    "url": track.get("url"),
                    "tags": [tag],
                })
                if song:
                    total_added += 1

            await db.commit()
            count = await SongService.get_song_count(db)
            logger.info(f"Tag '{tag}' done. {len(tracks)} fetched. Total in DB: {count}")

    logger.info(f"Phase 2 complete: processed {total_added} song entries")
    return total_added


async def phase3_enrichment(
    lastfm: LastFMService, session_factory: async_sessionmaker, limit: int = 200
):
    """
    Phase 3: Enrich seeded songs with full metadata via track.getInfo.
    Adds album, duration, detailed tags, and MusicBrainz ID.

    Limited to 200 songs per run to respect API rate limits.
    Re-run the script to continue enriching remaining songs.
    Already-enriched songs are automatically skipped.
    """
    logger.info("=" * 60)
    logger.info(f"PHASE 3: Enriching song details (limit={limit})...")
    logger.info("=" * 60)

    enriched_count = 0
    batch_count = 0

    async with session_factory() as db:
        songs = await SongService.get_songs_needing_enrichment(db, limit=limit)
        logger.info(f"Found {len(songs)} songs needing enrichment")

        for song in songs:
            info = await lastfm.get_track_info(song.artist, song.title)

            if not info:
                continue

            await SongService.upsert_song(db, {
                "title": info["title"],
                "artist": info["artist"],
                "album": info.get("album"),
                "duration_seconds": info.get("duration_seconds"),
                "tags": info.get("tags", []),
                "playcount": info.get("playcount", 0),
                "musicbrainz_id": info.get("musicbrainz_id"),
                "url": info.get("url"),
            })
            enriched_count += 1
            batch_count += 1

            if batch_count >= BATCH_SIZE:
                await db.commit()
                logger.info(f"Enriched {enriched_count}/{len(songs)} songs...")
                batch_count = 0

        await db.commit()

    logger.info(f"Phase 3 complete: enriched {enriched_count} songs")
    return enriched_count


async def main():
    """Entry point: runs all three ingestion phases and reports a summary."""
    logger.info("🎵 MoodSync Data Ingestion Pipeline Starting...")
    logger.info(f"Last.fm API Key: {'configured' if settings.lastfm_api_key else 'MISSING!'}")

    if not settings.lastfm_api_key or settings.lastfm_api_key == "PASTE_YOUR_KEY_HERE":
        logger.error("Last.fm API key not configured! Edit .env and set LASTFM_API_KEY")
        return

    engine = await create_db_engine()
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with LastFMService() as lastfm:
        chart_count = await phase1_chart_seeding(lastfm, session_factory)
        tag_count = await phase2_tag_seeding(lastfm, session_factory)
        enriched_count = await phase3_enrichment(lastfm, session_factory, limit=200)

    async with session_factory() as db:
        total = await SongService.get_song_count(db)

    logger.info("=" * 60)
    logger.info("🎵 INGESTION PIPELINE COMPLETE")
    logger.info(f"   Charts seeded:     {chart_count} entries")
    logger.info(f"   Tags seeded:       {tag_count} entries")
    logger.info(f"   Songs enriched:    {enriched_count}")
    logger.info(f"   Total songs in DB: {total}")
    logger.info("=" * 60)

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
