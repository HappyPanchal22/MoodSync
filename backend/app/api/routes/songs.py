"""
app/api/routes/songs.py - Song catalog endpoints with Redis caching.

GET /api/songs/        — paginated song list (cached)
GET /api/songs/stats   — catalog statistics (cached)
GET /api/songs/{id}    — single song by ID (cached)
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_cache
from app.core.database import get_db
from app.schemas.song import SongListResponse, SongResponse
from app.services.cache_service import CacheService
from app.services.song_service import SongService

router = APIRouter(prefix="/api/songs", tags=["songs"])


@router.get("/", response_model=SongListResponse)
async def list_songs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
):
    """
    Returns a paginated list of songs sorted by popularity.

    Cache strategy: cache-aside.
    1. Check Redis for cached response
    2. Cache hit → return immediately (no DB query)
    3. Cache miss → query PostgreSQL, store result in Redis, return

    TTL is set to 5 minutes (300 seconds). Song catalog changes only
    during ingestion runs, so 5-minute staleness is acceptable.
    """
    cache_key = cache.song_list_key(limit, offset)

    cached = await cache.get(cache_key)
    if cached:
        return SongListResponse(**cached)

    songs = await SongService.get_all_songs(db, limit=limit, offset=offset)
    total = await SongService.get_song_count(db)

    response = SongListResponse(
        total=total, limit=limit, offset=offset, songs=songs
    )

    await cache.set(cache_key, response.model_dump())

    return response


@router.get("/stats")
async def song_stats(
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
):
    """Returns catalog size. Cached for 5 minutes."""
    cache_key = "songs:stats"

    cached = await cache.get(cache_key)
    if cached:
        return cached

    total = await SongService.get_song_count(db)
    result = {
        "total_songs": total,
        "message": "Catalog is empty. Run the ingestion pipeline."
        if total == 0
        else f"Catalog has {total} songs.",
    }

    await cache.set(cache_key, result)
    return result


@router.get("/{song_id}", response_model=SongResponse)
async def get_song(
    song_id: UUID,
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache),
):
    """
    Returns a single song by UUID. Cached individually per song ID.
    Returns 404 if the song does not exist.
    """
    cache_key = cache.song_detail_key(str(song_id))

    cached = await cache.get(cache_key)
    if cached:
        return SongResponse(**cached)

    song = await SongService.get_by_id(db, song_id)
    if not song:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Song {song_id} not found.",
        )

    await cache.set(cache_key, SongResponse.model_validate(song).model_dump())
    return song
