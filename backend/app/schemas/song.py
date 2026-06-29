"""
app/schemas/song.py - Pydantic schemas for Song API input/output.

Schemas are NOT database models. They define the shape of data
crossing the API boundary — what comes in from clients and what
goes out in responses.
"""

from uuid import UUID
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class SongBase(BaseModel):
    """Fields shared by all song schema variants."""
    title: str
    artist: str
    album: Optional[str] = None
    genre: Optional[str] = None
    tags: list[str] = []
    duration_seconds: Optional[int] = None
    popularity_score: Optional[float] = 0.0
    lastfm_url: Optional[str] = None
    musicbrainz_id: Optional[str] = None


class SongResponse(SongBase):
    """
    Schema for song data returned by the API.

    Inherits all fields from SongBase and adds server-generated fields
    (id, timestamps) that the client never sends but always receives.
    """
    id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
    # from_attributes=True tells Pydantic to read data from object
    # attributes (SQLAlchemy model fields) instead of expecting a dict.
    # Without this, SongResponse(song) would fail because SQLAlchemy
    # objects aren't dicts. This is required for ORM integration.


class SongListResponse(BaseModel):
    """Paginated list of songs with metadata."""
    total: int
    limit: int
    offset: int
    songs: list[SongResponse]
