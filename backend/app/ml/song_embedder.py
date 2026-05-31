"""
app/ml/song_embedder.py - Song to Feature Vector Conversion

Converts songs into the same 5-dimensional vector space as mood vectors
so they can be compared directly in FAISS.

Two data sources handled:
    1. Songs WITH audio features (FMA dataset) — use real values
    2. Songs WITHOUT audio features (Last.fm only) — derive from tags

This is the "custom feature fusion" component from the architecture diagram.
"""

import numpy as np
from loguru import logger

from app.ml.mood_classifier import TAG_FEATURES, VECTOR_DIM


class SongEmbedder:
    """
    Converts a song's features and tags into a 5-dimensional vector.
    Vector dimensions: [energy, valence, tempo, danceability, acousticness]
    """

    def song_to_vector(self, song_data: dict) -> np.ndarray:
        """
        Converts a song dict to a feature vector.

        Priority:
        1. If song has real audio features → use them directly
        2. If song has tags → derive vector from tag feature map
        3. If neither → return default neutral vector

        Args:
            song_data: dict with keys: id, title, artist, tags,
                      and optionally: energy, valence, tempo,
                      danceability, acousticness
        """
        # Priority 1: Real audio features from FMA dataset
        if self._has_audio_features(song_data):
            return self._from_audio_features(song_data)

        # Priority 2: Derive from tags
        tags = song_data.get("tags") or []
        if tags:
            return self._from_tags(tags)

        # Priority 3: Default
        logger.debug(
            f"No features or tags for song: "
            f"{song_data.get('artist')} - {song_data.get('title')}"
        )
        return self._default_vector()

    def _has_audio_features(self, song_data: dict) -> bool:
        """Returns True if song has real audio features."""
        return any(
            song_data.get(f) is not None
            for f in ["energy", "valence", "tempo", "danceability"]
        )

    def _from_audio_features(self, song_data: dict) -> np.ndarray:
        """
        Builds vector from real audio features.
        Normalizes tempo from BPM (60-200) to 0-1 range.
        """
        tempo_raw = song_data.get("tempo") or 120
        tempo_normalized = min(max((tempo_raw - 60) / 140, 0.0), 1.0)

        vector = [
            song_data.get("energy") or 0.5,
            song_data.get("valence") or 0.5,
            tempo_normalized,
            song_data.get("danceability") or 0.5,
            song_data.get("acousticness") or 0.5,
        ]
        return np.array(vector, dtype=np.float32)

    def _from_tags(self, tags: list[str]) -> np.ndarray:
        """
        Derives vector by averaging the feature vectors of all tags.

        A song tagged ["energetic", "workout"] gets a vector that's
        the average of energetic's vector and workout's vector.
        This blends the characteristics of all its tags.
        """
        matched = []
        for tag in tags:
            tag_lower = tag.lower().strip()
            if tag_lower in TAG_FEATURES:
                matched.append(TAG_FEATURES[tag_lower])

        if not matched:
            return self._default_vector()

        return np.mean(matched, axis=0).astype(np.float32)

    def _default_vector(self) -> np.ndarray:
        """Neutral mid-range vector for songs with no usable data."""
        return np.array([0.5, 0.5, 0.5, 0.5, 0.5], dtype=np.float32)

    def embed_songs(self, songs: list[dict]) -> tuple[np.ndarray, list[str]]:
        """
        Embeds a list of songs into a matrix for FAISS indexing.

        Returns:
            vectors: numpy array of shape (n_songs, VECTOR_DIM)
            song_ids: list of song UUID strings in the same order

        The order matters — FAISS returns indices into this list,
        so songs[i] must correspond to vectors[i].
        """
        vectors = []
        song_ids = []

        for song in songs:
            vector = self.song_to_vector(song)
            vectors.append(vector)
            song_ids.append(str(song["id"]))

        if not vectors:
            return np.empty((0, VECTOR_DIM), dtype=np.float32), []

        return np.array(vectors, dtype=np.float32), song_ids
