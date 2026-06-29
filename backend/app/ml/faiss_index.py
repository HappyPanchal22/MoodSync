"""
app/ml/faiss_index.py - FAISS Vector Index Management

Manages the lifecycle of the FAISS index:
    - Building from song vectors
    - Saving to disk
    - Loading from disk on startup
    - Searching for nearest neighbors

The index is an in-memory data structure — fast to search but lost
on restart. We persist it to disk so we don't rebuild on every startup.
"""

import os
import pickle
from pathlib import Path

import faiss
import numpy as np
from loguru import logger

from app.ml.mood_classifier import VECTOR_DIM

INDEX_PATH = Path("data/faiss_index.bin")
SONG_IDS_PATH = Path("data/faiss_song_ids.pkl")


class FaissIndex:
    """
    Wraps a FAISS IndexFlatIP (Inner Product) index.

    IndexFlatIP computes exact inner product similarity.
    For normalized vectors, inner product = cosine similarity.
    We normalize all vectors before adding them so cosine
    similarity is what we're actually computing.

    WHY IndexFlatIP over IndexIVFFlat?
    IndexFlatIP: exact search, slower at massive scale, simple
    IndexIVFFlat: approximate search, faster at scale, needs training

    At 966 songs, exact search is instant. IndexFlatIP is correct here.
    At 10 million songs, we'd switch to IndexIVFFlat.
    """

    def __init__(self):
        self.index: faiss.IndexFlatIP | None = None
        self.song_ids: list[str] = []

    def build(self, vectors: np.ndarray, song_ids: list[str]) -> None:
        """
        Builds the FAISS index from song vectors.

        Steps:
        1. Normalize vectors (required for cosine similarity)
        2. Create IndexFlatIP
        3. Add all vectors
        4. Store song_ids mapping (index position → song UUID)
        """
        if len(vectors) == 0:
            logger.warning("No vectors to build index from.")
            return

        # Normalize vectors to unit length
        # After normalization, inner product = cosine similarity
        faiss.normalize_L2(vectors)

        self.index = faiss.IndexFlatIP(VECTOR_DIM)
        self.index.add(vectors)
        self.song_ids = song_ids

        logger.info(f"FAISS index built with {self.index.ntotal} vectors.")

    def search(self, query_vector: np.ndarray, k: int = 20) -> list[str]:
        """
        Finds the k most similar songs to the query vector.

        Returns list of song UUID strings ordered by similarity (best first).
        """
        if self.index is None or self.index.ntotal == 0:
            logger.warning("FAISS index is empty. Returning no results.")
            return []

        # Reshape to (1, VECTOR_DIM) — FAISS expects a 2D array
        query = query_vector.reshape(1, -1).astype(np.float32)

        # Normalize query vector for cosine similarity
        faiss.normalize_L2(query)

        # Limit k to available songs
        k = min(k, self.index.ntotal)

        # Search returns (distances, indices)
        # distances: similarity scores (higher = more similar)
        # indices: positions in our song_ids list
        distances, indices = self.index.search(query, k)

        results = []
        for idx, distance in zip(indices[0], distances[0]):
            if idx == -1:
                continue
            results.append(self.song_ids[idx])

        logger.info(f"FAISS search returned {len(results)} results.")
        return results

    def save(self) -> None:
        """Persists index and song_ids mapping to disk."""
        if self.index is None:
            logger.warning("No index to save.")
            return

        INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)

        faiss.write_index(self.index, str(INDEX_PATH))
        with open(SONG_IDS_PATH, "wb") as f:
            pickle.dump(self.song_ids, f)

        logger.info(f"FAISS index saved to {INDEX_PATH}")

    def load(self) -> bool:
        """
        Loads index from disk if it exists.
        Returns True if loaded successfully, False if index doesn't exist.
        """
        if not INDEX_PATH.exists() or not SONG_IDS_PATH.exists():
            logger.info("No saved FAISS index found. Will build on first request.")
            return False

        self.index = faiss.read_index(str(INDEX_PATH))
        with open(SONG_IDS_PATH, "rb") as f:
            self.song_ids = pickle.load(f)

        logger.info(
            f"FAISS index loaded from disk. "
            f"{self.index.ntotal} vectors, {len(self.song_ids)} songs."
        )
        return True

    @property
    def is_ready(self) -> bool:
        """Returns True if index exists and has vectors."""
        return self.index is not None and self.index.ntotal > 0
