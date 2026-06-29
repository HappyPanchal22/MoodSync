"""
tests/test_mood_classifier.py - Unit tests for the mood classifier.

UNIT TESTS: these test the MoodClassifier in isolation.
No database, no network, no other components. Just the function
and its inputs/outputs. They run in milliseconds.
"""

from app.ml.mood_classifier import MoodClassifier, VECTOR_DIM


# Index positions in the feature vector:
# [energy, valence, tempo, danceability, acousticness]
ENERGY = 0
VALENCE = 1
TEMPO = 2


def test_workout_returns_high_energy():
    """'workout' mood should produce a high-energy vector."""
    classifier = MoodClassifier()
    vector = classifier.text_to_vector("workout")
    assert vector[ENERGY] > 0.7, "Workout should be high energy"


def test_sad_returns_low_valence():
    """'sad' mood should produce a low-valence (unhappy) vector."""
    classifier = MoodClassifier()
    vector = classifier.text_to_vector("sad")
    assert vector[VALENCE] < 0.3, "Sad should have low valence"


def test_happy_returns_high_valence():
    """'happy' mood should produce a high-valence (positive) vector."""
    classifier = MoodClassifier()
    vector = classifier.text_to_vector("happy")
    assert vector[VALENCE] > 0.7, "Happy should have high valence"


def test_vector_has_correct_dimensions():
    """Every mood vector must have exactly VECTOR_DIM dimensions."""
    classifier = MoodClassifier()
    vector = classifier.text_to_vector("energetic")
    assert len(vector) == VECTOR_DIM, f"Vector must have {VECTOR_DIM} dimensions"


def test_empty_text_returns_default_vector():
    """Empty input should return a neutral default vector, not crash."""
    classifier = MoodClassifier()
    vector = classifier.text_to_vector("")
    # Default is neutral mid-range [0.5, 0.5, 0.5, 0.5, 0.5]
    assert len(vector) == VECTOR_DIM
    assert all(0.0 <= v <= 1.0 for v in vector), "All values in valid range"


def test_unknown_words_return_default():
    """Gibberish input should fall back to default, not crash."""
    classifier = MoodClassifier()
    vector = classifier.text_to_vector("xyzabc nonsense qwerty")
    assert len(vector) == VECTOR_DIM


def test_keyword_mapping_works():
    """'pumped' maps to 'energetic' tag → should be high energy."""
    classifier = MoodClassifier()
    vector = classifier.text_to_vector("pumped")
    assert vector[ENERGY] > 0.7, "'pumped' should map to high energy"


def test_mood_label_extraction():
    """get_mood_label should return a known label for known input."""
    classifier = MoodClassifier()
    label = classifier.get_mood_label("workout")
    assert label == "workout"


def test_multi_word_mood():
    """Multiple mood words should blend — 'happy workout' is valid."""
    classifier = MoodClassifier()
    vector = classifier.text_to_vector("happy workout")
    assert len(vector) == VECTOR_DIM
    # Should be energetic (workout) and positive (happy)
    assert vector[ENERGY] > 0.5
