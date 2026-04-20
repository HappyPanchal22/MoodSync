"""
backend/scripts/seed_lastfm.py - Last.fm Data Ingestion Pipeline

This script populates the MoodSync database with songs from Last.fm.
It runs in THREE phases, each building on the previous:

PHASE 1: Chart Seeding
  → Fetch top 200 globally popular tracks
  → These are our "anchor" songs with high-quality metadata
  
PHASE 2: Tag-Based Seeding  
  → Fetch top 50 tracks for each mood-related tag
  → Tags: chill, energetic, melancholy, happy, focus, workout, etc.
  → This ensures mood diversity in our catalog
  
PHASE 3: Detail Enrichment
  → For each seeded song, fetch full track info
  → Adds: album, duration, detailed tags, MusicBrainz ID
  → This is the "progressive enrichment" step

HOW TO RUN:
  docker compose exec api python -m scripts.seed_lastfm

WHY A SCRIPT (not an API endpoint)?
  Data ingestion is a one-time or periodic batch operation, not a
  user-facing request. Making it a script means:
  - It can run for minutes without HTTP timeout concerns
  - It can be scheduled as a cron job
  - It can be run manually during development
  - It doesn't consume API server resources

INTERVIEW EXPLANATION:
"The ingestion pipeline runs in three phases: bulk seeding from charts,
mood-targeted seeding via tags, and per-track enrichment. Each phase
commits in batches of 50 to avoid long-running transactions. The
pipeline is idempotent — running it twice doesn't create duplicates
because the song service uses upsert logic on (artist, title)."
"""

import asyncio
import sys
import os

# Add the backend directory to Python path so imports work
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from loguru import logger

from app.core.config import get_settings
from app.services.lastfm_service import LastFMService
from app.services.song_service import SongService
from app.core.database import Base

settings = get_settings()

# Mood-related tags we want to seed
# These were chosen to cover a wide emotional spectrum
# for the mood-based recommendation engine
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
    # Genre-mood hybrids (popular tags that imply mood)
    "indie", "electronic", "jazz", "classical",
    "hip-hop", "rock", "rnb", "folk",
]

BATCH_SIZE = 50  # Commit to DB every 50 songs
# WHY batch commits?
# Committing after every single INSERT is slow (each commit is a
# disk sync operation). Committing once after 10,000 inserts risks
# losing everything if something fails at INSERT #9,999.
# Batches of 50 balance speed and safety.


async def create_db_engine():
    """
    Create a standalone database engine for the script.
    
    WHY NOT reuse app/core/database.py engine?
    That engine is designed for the FastAPI app lifecycle.
    Scripts run independently — they need their own engine
    that they can create and dispose of cleanly.
    """
    engine = create_async_engine(settings.database_url, echo=False)
    # echo=False: Don't log every SQL query (too noisy for bulk ingestion)
    
    # Ensure tables exist
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    return engine


async def phase1_chart_seeding(
    lastfm: LastFMService, session_factory: async_sessionmaker
):
    """
    Phase 1: Seed database with globally popular tracks.
    
    Fetches top 200 tracks from Last.fm charts (4 pages of 50).
    These serve as our "anchor" dataset — popular songs with
    rich metadata that we'll build recommendations around.
    """
    logger.info("=" * 60)
    logger.info("PHASE 1: Seeding from global charts...")
    logger.info("=" * 60)

    total_added = 0

    for page in range(1, 5):  # Pages 1-4 = 200 tracks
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
            # Commit after each page (batch of 50)
            logger.info(
                f"Page {page} done. "
                f"Running total: {total_added} songs"
            )

    logger.info(f"Phase 1 complete: {total_added} songs from charts")
    return total_added


async def phase2_tag_seeding(
    lastfm: LastFMService, session_factory: async_sessionmaker
):
    """
    Phase 2: Seed tracks for each mood-related tag.
    
    This is where we build MOOD DIVERSITY. Without this phase,
    our catalog would be dominated by generic pop hits.
    By explicitly fetching "melancholy", "workout", "chill" tracks,
    we ensure the recommendation engine can serve any mood.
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
                    "tags": [tag],  # Tag from the source
                })
                if song:
                    total_added += 1

            await db.commit()
            count = await SongService.get_song_count(db)
            logger.info(
                f"Tag '{tag}' done. "
                f"{len(tracks)} fetched. "
                f"Total songs in DB: {count}"
            )

    logger.info(f"Phase 2 complete: processed {total_added} song entries")
    return total_added


async def phase3_enrichment(
    lastfm: LastFMService, session_factory: async_sessionmaker, limit: int = 200
):
    """
    Phase 3: Enrich seeded songs with detailed metadata.
    
    For each song that was quickly seeded in Phase 1/2, we now
    call track.getInfo to get the full picture: album name,
    duration, detailed tags, and MusicBrainz ID.
    
    WHY limit? track.getInfo is one API call per song. With 500+
    songs, that's 500 API calls. We limit to 200 per run to stay
    within reasonable rate limits. Run the script again to continue.
    
    The pipeline is IDEMPOTENT: songs already enriched are skipped
    because get_songs_without_details only returns un-enriched songs.
    """
    logger.info("=" * 60)
    logger.info(f"PHASE 3: Enriching song details (limit={limit})...")
    logger.info("=" * 60)

    enriched_count = 0
    batch_count = 0

    async with session_factory() as db:
        songs = await SongService.get_songs_without_details(db, limit=limit)
        logger.info(f"Found {len(songs)} songs needing enrichment")

        for i, song in enumerate(songs):
            info = await lastfm.get_track_info(song.artist, song.title)

            if not info:
                continue

            # Update the song with enriched data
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

            # Commit in batches
            if batch_count >= BATCH_SIZE:
                await db.commit()
                logger.info(
                    f"Enriched {enriched_count}/{len(songs)} songs..."
                )
                batch_count = 0

        # Final commit for remaining songs
        await db.commit()

    logger.info(f"Phase 3 complete: enriched {enriched_count} songs")
    return enriched_count


async def main():
    """
    Main entry point for the ingestion pipeline.
    
    Creates the database engine, runs all three phases,
    and reports a summary.
    """
    logger.info("🎵 MoodSync Data Ingestion Pipeline Starting...")
    logger.info(f"Last.fm API Key: {'configured' if settings.lastfm_api_key else 'MISSING!'}")

    if not settings.lastfm_api_key or settings.lastfm_api_key == "PASTE_YOUR_KEY_HERE":
        logger.error(
            "Last.fm API key not configured! "
            "Edit .env and set LASTFM_API_KEY"
        )
        return

    # Create database engine and session factory
    engine = await create_db_engine()
    session_factory = async_sessionmaker(engine, class_=AsyncSession)

    async with LastFMService() as lastfm:
        # Phase 1: Chart seeding
        chart_count = await phase1_chart_seeding(lastfm, session_factory)

        # Phase 2: Tag-based seeding
        tag_count = await phase2_tag_seeding(lastfm, session_factory)

        # Phase 3: Enrichment
        enriched_count = await phase3_enrichment(lastfm, session_factory, limit=200)

    # Final summary
    async with session_factory() as db:
        total = await SongService.get_song_count(db)

    logger.info("=" * 60)
    logger.info("🎵 INGESTION PIPELINE COMPLETE")
    logger.info(f"   Charts seeded:    {chart_count} entries")
    logger.info(f"   Tags seeded:      {tag_count} entries")
    logger.info(f"   Songs enriched:   {enriched_count}")
    logger.info(f"   Total songs in DB: {total}")
    logger.info("=" * 60)

    # Cleanup
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
