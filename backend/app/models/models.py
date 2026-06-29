"""
app/models/models.py - Database Models (SQLAlchemy ORM)

These Python classes map directly to PostgreSQL tables.
When you write User(email="bhumi@gmail.com"), SQLAlchemy translates
that into: INSERT INTO users (email) VALUES ('bhumi@gmail.com');

SCHEMA DESIGN DECISIONS (interview-critical):

1. WHY SEPARATE songs AND song_features TABLES?
   Not every song will have audio features (Last.fm songs won't initially).
   By separating them, we can have a complete song catalog AND gradually
   enrich songs with features as we process them. This is called
   "progressive enrichment" - the system works with partial data.

2. WHY listening_history IS ITS OWN TABLE (not a JSON column on users)?
   Because we need to QUERY it - "show me what this user listened to in
   the last 7 days, grouped by mood." That's a SQL query with WHERE, 
   GROUP BY, and ORDER BY. If it were JSON inside users, every query
   would require parsing the entire JSON blob. Relational modeling
   lets PostgreSQL use indexes for fast lookups.

3. WHY UUIDs instead of auto-incrementing integers for IDs?
   - Security: Sequential IDs leak information (user #1000 tells an attacker
     you have ~1000 users). UUIDs are random and reveal nothing.
   - Distributed systems: If you ever shard across multiple DB servers,
     auto-increment IDs collide. UUIDs are globally unique by design.
   - Google interview answer: "I used UUIDs for primary keys to support
     potential future database sharding and to prevent enumeration attacks."
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Column,
    String,
    Float,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    Text,
    Index,
)
from sqlalchemy.dialects.postgresql import UUID, ARRAY, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class User(Base):
    """
    Users table - stores account information and preferences.
    
    This is the ROOT entity. Everything else references back to a user.
    """
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # UUID primary key. uuid.uuid4() generates a random UUID on insertion.
    
    email = Column(String(255), unique=True, nullable=False, index=True)
    # unique=True: No two users can have the same email.
    # nullable=False: Email is required (can't create a user without it).
    # index=True: Creates a B-tree index on email for fast lookups.
    # WHY index email? Because every login query is:
    #   SELECT * FROM users WHERE email = 'bhumi@gmail.com'
    # Without an index, PostgreSQL scans ALL rows. With an index,
    # it's O(log n) - jumps directly to the matching row.

    username = Column(String(50), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    # NEVER store plain text passwords. We store a bcrypt hash.
    # Even if the DB is breached, attackers can't recover passwords.

    display_name = Column(String(100), nullable=True)
    
    is_active = Column(Boolean, default=True)
    # Soft delete pattern: instead of DELETE FROM users WHERE id = ...,
    # we SET is_active = false. This preserves data integrity
    # (their listening history still references valid user IDs)
    # and allows account recovery.

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    # server_default=func.now(): PostgreSQL generates the timestamp,
    # not Python. This ensures consistency even if app servers have
    # slightly different clocks (important in distributed systems).
    # onupdate=func.now(): Automatically updates when the row changes.

    # Relationships (ORM convenience - not actual DB columns)
    listening_history = relationship(
        "ListeningHistory", back_populates="user", lazy="selectin"
    )
    # lazy="selectin": When we load a user, SQLAlchemy loads their
    # listening history in a SINGLE additional query using SELECT...IN.
    # Alternatives:
    # - "lazy" (default): Loads on first access (can cause N+1 problem)
    # - "joined": Uses JOIN (one query but wider result set)
    # - "selectin": Uses a second query with IN clause (best balance)

    def __repr__(self):
        return f"<User {self.username}>"


class Song(Base):
    """
    Songs table - the music catalog.
    
    Contains metadata about each track. Audio features live
    in a separate table (SongFeatures) because not every song
    will have features computed yet.
    """
    __tablename__ = "songs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    title = Column(String(500), nullable=False)
    artist = Column(String(500), nullable=False)
    album = Column(String(500), nullable=True)
    
    # External IDs for cross-referencing across data sources
    lastfm_url = Column(String(1000), nullable=True)
    musicbrainz_id = Column(String(36), nullable=True, unique=True, index=True)
    fma_track_id = Column(Integer, nullable=True, unique=True, index=True)
    # WHY multiple external IDs?
    # Last.fm identifies songs by artist+title.
    # MusicBrainz uses UUIDs.
    # FMA uses integer track IDs.
    # To cross-reference (e.g., find FMA audio features for a Last.fm track),
    # we need all three. MusicBrainz is the "Rosetta Stone" that connects them.

    genre = Column(String(100), nullable=True)
    tags = Column(ARRAY(String), nullable=True)
    # ARRAY type: PostgreSQL natively supports arrays.
    # tags = ['rock', 'indie', 'melancholy', '2020s']
    # This is better than a separate tags table for our use case because:
    # - Tags are read-heavy, write-once (set when ingested, rarely changed)
    # - We don't need to query "all songs with tag X" at high frequency
    # - Simpler schema, fewer JOINs
    # Trade-off: If we needed tag analytics ("most popular tags"), 
    # a separate table would be better.

    duration_seconds = Column(Integer, nullable=True)
    year = Column(Integer, nullable=True)
    
    popularity_score = Column(Float, nullable=True, default=0.0)
    # Computed from Last.fm play counts. Used for breaking ties
    # when two songs have similar recommendation scores.

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    features = relationship("SongFeatures", back_populates="song", uselist=False)
    # uselist=False: One song has ONE features row (one-to-one relationship).
    # Without uselist=False, SQLAlchemy would return a list.

    # Composite index for the most common query pattern
    __table_args__ = (
        Index("ix_songs_artist_title", "artist", "title"),
        # COMPOSITE INDEX: Speeds up queries that filter by BOTH artist AND title.
        # Example: SELECT * FROM songs WHERE artist = 'Radiohead' AND title = 'Creep'
        # A single-column index on artist alone wouldn't help with the title filter.
        # This is the query our Last.fm integration runs to check for duplicates.
    )

    def __repr__(self):
        return f"<Song {self.artist} - {self.title}>"


class SongFeatures(Base):
    """
    Audio features for songs - the numerical DNA of each track.
    
    These features come from the FMA dataset (pre-computed) or could be
    extracted from audio using librosa. They power the content-based
    recommendation engine.
    
    Separated from Song because:
    - Not every song has features yet (progressive enrichment)
    - Features are large (high-dimensional vector) and accessed differently
    - Follows Single Responsibility: Song = metadata, SongFeatures = analysis
    """
    __tablename__ = "song_features"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    song_id = Column(
        UUID(as_uuid=True),
        ForeignKey("songs.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    # ForeignKey: Links this row to a specific song.
    # ondelete="CASCADE": If the song is deleted, its features are
    # automatically deleted too. No orphaned feature rows.
    # unique=True: One features row per song (enforced at DB level).

    # Core audio features (from FMA or computed via librosa)
    tempo = Column(Float, nullable=True)            # BPM (beats per minute)
    energy = Column(Float, nullable=True)            # 0.0 to 1.0, how "intense"
    valence = Column(Float, nullable=True)           # 0.0 to 1.0, musical "happiness"
    danceability = Column(Float, nullable=True)      # 0.0 to 1.0, rhythm regularity
    acousticness = Column(Float, nullable=True)      # 0.0 to 1.0, acoustic vs electronic
    instrumentalness = Column(Float, nullable=True)  # 0.0 to 1.0, no vocals vs vocals
    speechiness = Column(Float, nullable=True)       # 0.0 to 1.0, spoken word content
    loudness = Column(Float, nullable=True)          # Average dB level

    # High-dimensional features stored as JSON
    # These are the features we'll convert to embeddings for FAISS
    mfcc_mean = Column(JSONB, nullable=True)
    # MFCC (Mel-Frequency Cepstral Coefficients): A compact representation
    # of the audio's spectral shape. Think of it as a "fingerprint" of
    # how the song sounds. Typically 13-20 numbers.
    # WHY JSONB? It's a list of floats [0.23, -1.45, 0.87, ...].
    # JSONB is PostgreSQL's binary JSON type - stored efficiently and
    # supports indexing. We could use ARRAY(Float) but JSONB is more
    # flexible for variable-length feature vectors.

    spectral_contrast = Column(JSONB, nullable=True)
    chroma = Column(JSONB, nullable=True)
    # Chroma: Represents the 12 pitch classes (C, C#, D, ..., B).
    # Captures harmonic/melodic content. Useful for mood detection
    # because minor keys (sad) vs major keys (happy) show up here.

    # The full embedding vector used by FAISS for similarity search
    embedding = Column(JSONB, nullable=True)
    # This is the final combined vector (e.g., 128 dimensions) that
    # represents the song in our recommendation space.
    # We store it here AND in the FAISS index. FAISS is for fast search,
    # PostgreSQL is for persistence (rebuild FAISS if needed).

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationship back to Song
    song = relationship("Song", back_populates="features")

    def __repr__(self):
        return f"<SongFeatures for song_id={self.song_id}>"


class ListeningHistory(Base):
    """
    Tracks what users listen to and how they feel about it.
    
    This is the CORE DATA for the recommendation engine.
    Each row = "User X listened to Song Y at Time Z, feeling Mood W"
    
    Over time, this table grows large. That's expected.
    The indexes below ensure queries stay fast.
    """
    __tablename__ = "listening_history"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    song_id = Column(
        UUID(as_uuid=True),
        ForeignKey("songs.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Context at time of listening
    mood_input = Column(Text, nullable=True)
    # The raw text the user typed: "feeling tired after a long run"
    
    mood_vector = Column(JSONB, nullable=True)
    # The numerical mood representation after NLP processing.
    # Example: {"joy": 0.1, "sadness": 0.0, "energy": 0.7, "calm": 0.3}
    # Stored as JSONB for flexible schema (mood dimensions might change).

    mood_label = Column(String(50), nullable=True)
    # Simplified mood category: "energetic", "melancholy", "focused", etc.

    rating = Column(Integer, nullable=True)
    # Optional 1-5 star rating. Null if the user didn't rate.
    # Used to weight recommendations: songs rated 5 influence future
    # recommendations more than songs rated 2.

    listened_at = Column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    # Indexed because the taste evolution tracker queries:
    # "What did user X listen to in the last 7 days?"
    # Without an index on listened_at, this scans the entire table.

    # Relationships
    user = relationship("User", back_populates="listening_history")
    song = relationship("Song")

    __table_args__ = (
        Index("ix_history_user_listened", "user_id", "listened_at"),
        # COMPOSITE INDEX on (user_id, listened_at)
        # Optimizes the most critical query:
        #   SELECT * FROM listening_history 
        #   WHERE user_id = ? 
        #   ORDER BY listened_at DESC 
        #   LIMIT 50
        # PostgreSQL can use this single index to both filter by user
        # AND sort by time. Without it, it filters by user first,
        # then sorts all their history in memory.
    )

    def __repr__(self):
        return f"<ListeningHistory user={self.user_id} song={self.song_id}>"
