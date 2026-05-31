"""
app/ml/mood_classifier.py - Text to Mood Vector Conversion

Converts natural language mood input into a 5-dimensional feature vector
that can be compared against song vectors in the FAISS index.

The 5 dimensions mirror audio features:
    [energy, valence, tempo, danceability, acousticness]

Two-stage approach:
    Stage 1: Keyword matching against known mood tags
             Fast, no model required, works for common inputs
    Stage 2: Fallback defaults for unknown inputs
"""

import numpy as np
from loguru import logger

# Each tag maps to [energy, valence, tempo, danceability, acousticness]
TAG_FEATURES: dict[str, list[float]] = {
    "energetic":    [0.9, 0.7, 0.8, 0.8, 0.1],
    "workout":      [0.95, 0.6, 0.85, 0.7, 0.05],
    "party":        [0.85, 0.9, 0.8, 0.95, 0.1],
    "upbeat":       [0.7, 0.85, 0.7, 0.75, 0.2],
    "chill":        [0.3, 0.6, 0.3, 0.4, 0.5],
    "relax":        [0.2, 0.55, 0.25, 0.3, 0.6],
    "ambient":      [0.15, 0.5, 0.2, 0.2, 0.7],
    "sleep":        [0.1, 0.4, 0.15, 0.1, 0.8],
    "happy":        [0.7, 0.95, 0.65, 0.7, 0.3],
    "feel good":    [0.65, 0.9, 0.6, 0.65, 0.35],
    "summer":       [0.7, 0.85, 0.65, 0.7, 0.3],
    "sad":          [0.2, 0.1, 0.3, 0.2, 0.6],
    "melancholy":   [0.25, 0.15, 0.25, 0.15, 0.65],
    "heartbreak":   [0.3, 0.1, 0.3, 0.2, 0.55],
    "focus":        [0.4, 0.5, 0.4, 0.3, 0.5],
    "study":        [0.3, 0.45, 0.35, 0.25, 0.6],
    "instrumental": [0.4, 0.5, 0.4, 0.3, 0.6],
    "indie":        [0.5, 0.6, 0.5, 0.5, 0.5],
    "electronic":   [0.7, 0.6, 0.7, 0.75, 0.05],
    "jazz":         [0.4, 0.6, 0.4, 0.5, 0.7],
    "classical":    [0.4, 0.5, 0.4, 0.2, 0.9],
    "hip-hop":      [0.7, 0.6, 0.7, 0.85, 0.1],
    "rock":         [0.8, 0.5, 0.75, 0.6, 0.2],
    "rnb":          [0.5, 0.65, 0.5, 0.7, 0.3],
    "folk":         [0.3, 0.6, 0.35, 0.35, 0.85],
}

KEYWORD_MAP: dict[str, str] = {
    "pumped": "energetic", "hyped": "energetic", "excited": "energetic",
    "tired": "chill", "exhausted": "relax", "sleepy": "sleep", "lazy": "chill",
    "happy": "happy", "sad": "sad", "depressed": "melancholy",
    "heartbroken": "heartbreak", "lonely": "sad", "joyful": "happy",
    "melancholic": "melancholy", "upset": "sad", "angry": "rock",
    "calm": "relax", "peaceful": "ambient", "anxious": "focus",
    "stressed": "chill", "motivated": "workout", "focused": "focus",
    "romantic": "rnb", "nostalgic": "indie", "bored": "upbeat",
    "dance": "party", "gym": "workout", "run": "workout",
    "running": "workout", "studying": "study", "reading": "focus",
    "working": "focus", "driving": "upbeat", "morning": "upbeat",
    "night": "chill", "rain": "melancholy", "sunny": "summer",
    "winter": "melancholy",
}

VECTOR_DIM = 5


class MoodClassifier:
    """
    Converts natural language mood text into a 5-dimensional feature vector.
    Vector represents: [energy, valence, tempo, danceability, acousticness]
    """

    def text_to_vector(self, mood_text: str) -> np.ndarray:
        """
        Converts mood text to a 5-dimensional numpy array.

        1. Tokenize input into words
        2. For each word, check keyword map to get tag
        3. For each tag, look up its feature vector
        4. Average all matched vectors
        5. If no matches, return neutral default
        """
        if not mood_text or not mood_text.strip():
            return self._default_vector()

        words = mood_text.lower().strip().split()
        matched_vectors = []

        for word in words:
            if word in TAG_FEATURES:
                matched_vectors.append(TAG_FEATURES[word])
                continue
            if word in KEYWORD_MAP:
                tag = KEYWORD_MAP[word]
                if tag in TAG_FEATURES:
                    matched_vectors.append(TAG_FEATURES[tag])

        # Multi-word tag matching (e.g. "feel good", "hip-hop")
        text_lower = mood_text.lower()
        for tag in TAG_FEATURES:
            if " " in tag and tag in text_lower:
                matched_vectors.append(TAG_FEATURES[tag])

        if not matched_vectors:
            logger.info(f"No mood keywords in '{mood_text}', using default")
            return self._default_vector()

        result = np.mean(matched_vectors, axis=0).astype(np.float32)
        logger.info(f"Mood vector for '{mood_text}': {result}")
        return result

    def _default_vector(self) -> np.ndarray:
        """Neutral mid-range vector when no keywords match."""
        return np.array([0.5, 0.5, 0.5, 0.5, 0.5], dtype=np.float32)

    def get_mood_label(self, mood_text: str) -> str:
        """Returns human-readable mood label for storing in listening_history."""
        words = mood_text.lower().strip().split()
        for word in words:
            if word in TAG_FEATURES:
                return word
            if word in KEYWORD_MAP:
                return KEYWORD_MAP[word]
        return "unknown"
