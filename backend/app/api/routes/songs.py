"""
app/api/routes/songs.py - Song API Endpoints

These are the HTTP endpoints for browsing the song catalog.
They sit at the TOP of the layered architecture:

    HTTP Request → Route (this file) → Service → Model → Database

Routes are THIN. They handle:
- Request parsing (query params, path params)
- Calling the service layer
- Formatting the response


"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.song_service import SongService

# Create a router with prefix and tag
# All endpoints here will be at /api/songs/...
router = APIRouter(prefix="/api/songs", tags=["songs"])


@router.get("/")
async def list_songs(
    limit: int = Query(default=20, ge=1, le=100, description="Number of songs to return"),
    offset: int = Query(default=0, ge=0, description="Offset for pagination"),
    db: AsyncSession = Depends(get_db),
):
    """
    List songs in the catalog, sorted by popularity.
    
    Pagination:
    - /api/songs/?limit=20&offset=0  → first 20 songs
    - /api/songs/?limit=20&offset=20 → next 20 songs
    
    Query() provides:
    - Default values (limit=20, offset=0)
    - Validation (ge=1 means "greater than or equal to 1")
    - Auto-generated docs in Swagger UI
    
    Depends(get_db) injects a database session using FastAPI's
    dependency injection. The session is automatically closed
    after the response is sent.
    """
    songs = await SongService.get_all_songs(db, limit=limit, offset=offset)
    total = await SongService.get_song_count(db)
    
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "songs": [
            {
                "id": str(song.id),
                "title": song.title,
                "artist": song.artist,
                "album": song.album,
                "genre": song.genre,
                "tags": song.tags or [],
                "duration_seconds": song.duration_seconds,
                "popularity_score": song.popularity_score,
                "lastfm_url": song.lastfm_url,
                "musicbrainz_id": song.musicbrainz_id,
            }
            for song in songs
        ],
    }
    


@router.get("/stats")
async def song_stats(db: AsyncSession = Depends(get_db)):
    """
    Quick statistics about the song catalog.
    
    Useful for monitoring: "Did the ingestion pipeline run?"
    Check /api/songs/stats → if total is 0, something went wrong.
    """
    total = await SongService.get_song_count(db)
    
    return {
        "total_songs": total,
        "message": "Catalog is empty. Run the ingestion pipeline."
        if total == 0
        else f"Catalog has {total} songs.",
    }
