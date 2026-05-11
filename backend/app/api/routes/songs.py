"""
app/api/routes/songs.py - Song catalog endpoints.

GET /api/songs/        — paginated song list
GET /api/songs/stats   — catalog statistics
GET /api/songs/{id}    — single song by ID
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.song import SongListResponse, SongResponse
from app.services.song_service import SongService

router = APIRouter(prefix="/api/songs", tags=["songs"])


@router.get("/", response_model=SongListResponse)
async def list_songs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """
    List songs in the catalog, sorted by popularity descending.
    Supports pagination via limit and offset query parameters.
    """
    songs = await SongService.get_all_songs(db, limit=limit, offset=offset)
    total = await SongService.get_song_count(db)

    return SongListResponse(total=total, limit=limit, offset=offset, songs=songs)


@router.get("/stats")
async def song_stats(db: AsyncSession = Depends(get_db)):
    """Returns a summary of the current song catalog size."""
    total = await SongService.get_song_count(db)
    return {
        "total_songs": total,
        "message": "Catalog is empty. Run the ingestion pipeline."
        if total == 0
        else f"Catalog has {total} songs.",
    }


@router.get("/{song_id}", response_model=SongResponse)
async def get_song(song_id: UUID, db: AsyncSession = Depends(get_db)):
    """
    Fetch a single song by its UUID.
    Returns 404 if the song does not exist.
    """
    song = await SongService.get_by_id(db, song_id)
    if not song:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Song {song_id} not found.",
        )
    return song
