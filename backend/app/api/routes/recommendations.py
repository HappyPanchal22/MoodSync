"""
app/api/routes/recommendations.py - Recommendation endpoints.

POST /api/recommendations  — get songs matching a mood description
GET  /api/recommendations/rebuild — rebuild FAISS index (admin)
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.ml.recommender import recommender
from app.models.models import User
from app.schemas.song import SongResponse

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


class RecommendationRequest(BaseModel):
    mood_text: str
    limit: int = 20


class RecommendationResponse(BaseModel):
    mood_text: str
    mood_label: str
    mood_vector: list[float]
    songs: list[SongResponse]
    total: int


@router.post("/", response_model=RecommendationResponse)
async def get_recommendations(
    request: RecommendationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Returns song recommendations matching the user's mood.

    Synchronous — user waits for this response because they need
    the results immediately to continue. FAISS search is fast enough
    (~200ms total) that waiting is acceptable.
    """
    if not request.mood_text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mood text cannot be empty.",
        )

    songs, mood_label, mood_vector = await recommender.get_recommendations(
        mood_text=request.mood_text,
        db=db,
        limit=min(request.limit, 50),
    )

    return RecommendationResponse(
        mood_text=request.mood_text,
        mood_label=mood_label,
        mood_vector=mood_vector,
        songs=songs,
        total=len(songs),
    )


@router.post("/rebuild")
async def rebuild_index(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Rebuilds the FAISS index from current song catalog.
    Called after ingestion pipeline adds new songs.
    """
    await recommender.rebuild_index(db)
    return {"status": "success", "message": "FAISS index rebuilt."}


@router.get("/health")
async def recommendation_health():
    """Returns current state of the recommendation engine."""
    return {
        "index_ready": recommender.faiss_index.is_ready,
        "total_songs_indexed": recommender.faiss_index.index.ntotal
        if recommender.faiss_index.is_ready
        else 0,
    }
