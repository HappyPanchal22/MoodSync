"""
app/ml/recommender.py - Recommendation Orchestrator

The single entry point for all recommendation logic.
Coordinates mood classification, FAISS search, and result fetching.

This is what the architecture diagram calls "called by backend, not exposed directly."
FastAPI calls recommender.get_recommendations() — it never touches
MoodClassifier or FaissIndex directly.
"""

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.ml.faiss_index import FaissIndex
from app.ml.mood_classifier import MoodClassifier
from app.ml.song_embedder import SongEmbedder
from app.models.models import Song
from sqlalchemy import select


class Recommender:
    """
    Orchestrates the recommendation pipeline:
    Text → MoodClassifier → vector → FaissIndex → song IDs → PostgreSQL → songs
    """

    def __init__(self):
        self.mood_classifier = MoodClassifier()
        self.song_embedder = SongEmbedder()
        self.faiss_index = FaissIndex()
        self._initialized = False

    async def initialize(self, db: AsyncSession) -> None:
        """
        Loads or builds the FAISS index.
        Called once at API startup via the lifespan function in main.py.

        If index exists on disk → load it (fast, ~100ms)
        If not → build from all songs in DB (slow, ~2s, runs once)
        """
        if self._initialized:
            return

        # Try loading from disk first
        if self.faiss_index.load():
            self._initialized = True
            logger.info("Recommender initialized from saved index.")
            return

        # Build fresh index from database
        logger.info("Building FAISS index from database...")
        await self._build_index(db)
        self._initialized = True

    async def _build_index(self, db: AsyncSession) -> None:
        """
        Fetches all songs from PostgreSQL, embeds them, builds FAISS index.
        Saves index to disk so next startup is fast.
        """
        result = await db.execute(select(Song))
        songs = result.scalars().all()

        if not songs:
            logger.warning("No songs in database. Index not built.")
            return

        song_dicts = [
            {
                "id": str(song.id),
                "title": song.title,
                "artist": song.artist,
                "tags": song.tags or [],
                "energy": None,
                "valence": None,
                "tempo": None,
                "danceability": None,
                "acousticness": None,
            }
            for song in songs
        ]

        vectors, song_ids = self.song_embedder.embed_songs(song_dicts)
        self.faiss_index.build(vectors, song_ids)
        self.faiss_index.save()

        logger.info(f"Index built and saved. {len(song_ids)} songs indexed.")

    async def get_recommendations(
        self,
        mood_text: str,
        db: AsyncSession,
        limit: int = 20,
    ) -> tuple[list[Song], str, list[float]]:
        """
        Main recommendation method. Called by the FastAPI route.

        Args:
            mood_text: User's natural language mood input
            db: Database session for fetching song details
            limit: Number of recommendations to return

        Returns:
            tuple of:
                - List of Song objects
                - mood_label (human readable, e.g. "energetic")
                - mood_vector (list of 5 floats, for storing in history)
        """
        if not self._initialized:
            await self.initialize(db)

        # Step 1: Convert mood text to vector
        mood_vector = self.mood_classifier.text_to_vector(mood_text)
        mood_label = self.mood_classifier.get_mood_label(mood_text)

        logger.info(
            f"Getting recommendations for: '{mood_text}' "
            f"(label={mood_label}, vector={mood_vector})"
        )

        # Step 2: FAISS search — find most similar song IDs
        song_ids = self.faiss_index.search(mood_vector, k=limit)

        if not song_ids:
            logger.warning("FAISS returned no results. Falling back to popular songs.")
            return await self._fallback_popular(db, limit), mood_label, mood_vector.tolist()

        # Step 3: Fetch full song objects from PostgreSQL
        from sqlalchemy.dialects.postgresql import UUID as PG_UUID
        import uuid

        uuid_list = [uuid.UUID(sid) for sid in song_ids]
        result = await db.execute(
            select(Song).where(Song.id.in_(uuid_list))
        )
        songs = result.scalars().all()

        # Reorder to match FAISS ranking (SQL IN doesn't preserve order)
        song_map = {str(song.id): song for song in songs}
        ordered_songs = [
            song_map[sid] for sid in song_ids if sid in song_map
        ]

        logger.info(f"Returning {len(ordered_songs)} recommendations.")
        return ordered_songs, mood_label, mood_vector.tolist()

    async def _fallback_popular(
        self, db: AsyncSession, limit: int
    ) -> list[Song]:
        """
        Returns most popular songs when FAISS has no results.
        Fallback ensures the API always returns something useful.
        """
        result = await db.execute(
            select(Song)
            .order_by(Song.popularity_score.desc())
            .limit(limit)
        )
        return result.scalars().all()

    async def rebuild_index(self, db: AsyncSession) -> None:
        """
        Forces a full index rebuild. Called by Celery task after
        new songs are added to the catalog.
        """
        logger.info("Rebuilding FAISS index...")
        self._initialized = False
        await self._build_index(db)
        self._initialized = True


# Global singleton — one recommender instance shared across all requests
# This is important: FAISS index lives in memory, we don't want to
# rebuild it on every request
recommender = Recommender()
