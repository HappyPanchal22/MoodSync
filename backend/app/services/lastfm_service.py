"""
app/services/lastfm_service.py - Last.fm API Client

This is the service layer for all Last.fm API interactions.
It handles the messy details of HTTP communication so the rest
of the codebase doesn't have to think about rate limits, retries,
or response parsing.

DESIGN PATTERN: Repository/Service Pattern
- This service OWNS all communication with Last.fm
- No other file in the project should import httpx to call Last.fm
- If Last.fm changes their API, we only update THIS file

WHY ASYNC?
Last.fm API calls take 100-500ms each (network round trip).
If we need 100 songs, that's 10-50 seconds synchronously.
With async, we can have multiple requests in-flight simultaneously
while respecting rate limits. A 100-song fetch drops to ~5 seconds.

RATE LIMITING STRATEGY:
Last.fm doesn't publish exact limits, but community consensus is
~5 requests/second. We use asyncio.Semaphore to cap concurrent
requests and add a small delay between calls. This is a "token bucket"
approach - simple but effective.
"""

import asyncio
from typing import Optional

import httpx
from loguru import logger

from app.core.config import get_settings

settings = get_settings()


class LastFMService:
    """
    Async client for the Last.fm API.
    
    Usage:
        async with LastFMService() as lastfm:
            tracks = await lastfm.get_top_tracks(limit=50)
            
    WHY "async with"? (Context Manager Pattern)
    The httpx.AsyncClient maintains a connection pool internally.
    "async with" guarantees the pool is properly closed when we're done,
    even if an error occurs. Without this, connections leak and
    eventually your OS runs out of file descriptors.
    """

    # Class-level rate limiter shared across all instances
    # Semaphore(5) = max 5 concurrent requests at any time
    _semaphore = asyncio.Semaphore(5)
    _request_delay = 0.2  # 200ms between requests (5 req/sec)

    def __init__(self):
        self.base_url = settings.lastfm_base_url
        self.api_key = settings.lastfm_api_key
        self.client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self):
        """Called when entering 'async with LastFMService() as lastfm:'"""
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0),
            # 30 second timeout. Default is 5s which is too aggressive
            # for Last.fm - their API can be slow under load.
            # In production, you'd tune this based on observed P99 latency.
            limits=httpx.Limits(
                max_connections=10,
                max_keepalive_connections=5,
            ),
            # Connection pool limits:
            # max_connections=10: Never open more than 10 TCP connections to Last.fm
            # max_keepalive=5: Keep 5 idle connections alive for reuse
            # This prevents overwhelming Last.fm while allowing concurrency.
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Called when exiting the 'async with' block. Cleans up connections."""
        if self.client:
            await self.client.aclose()

    async def _make_request(
        self, method: str, params: dict = None, retries: int = 3
    ) -> Optional[dict]:
        """
        Core request method with rate limiting and retry logic.
        
        Every Last.fm API call goes through this method. It handles:
        1. Rate limiting (semaphore + delay)
        2. Parameter construction (adds api_key and format)
        3. HTTP request execution
        4. Error handling with retries
        5. Response parsing
        
        Parameters:
            method: Last.fm API method name (e.g., "chart.getTopTracks")
            params: Additional query parameters
            retries: Number of retry attempts on failure
            
        Returns:
            Parsed JSON response dict, or None if all retries failed.
            
        WHY RETURN None INSTEAD OF RAISING?
        For data ingestion, we want to be fault-tolerant. If one track's
        info fails to fetch, we skip it and continue with the rest.
        Raising an exception would abort the entire ingestion pipeline.
        The caller checks for None and handles it appropriately.
        """
        # Build query parameters
        request_params = {
            "method": method,
            "api_key": self.api_key,
            "format": "json",
        }
        if params:
            request_params.update(params)

        for attempt in range(1, retries + 1):
            # Acquire semaphore (blocks if 5 requests are already in-flight)
            async with self._semaphore:
                try:
                    # Small delay to respect rate limits
                    await asyncio.sleep(self._request_delay)

                    response = await self.client.get(
                        self.base_url, params=request_params
                    )
                    response.raise_for_status()
                    # raise_for_status() throws an exception for 4xx/5xx responses.
                    # This is cleaner than checking response.status_code manually.

                    data = response.json()

                    # Last.fm returns errors INSIDE a 200 response (annoying).
                    # Example: {"error": 6, "message": "Track not found"}
                    if "error" in data:
                        logger.warning(
                            f"Last.fm API error: {data.get('message', 'Unknown')} "
                            f"(method={method}, attempt={attempt}/{retries})"
                        )
                        if attempt == retries:
                            return None
                        # Exponential backoff: 1s, 2s, 4s
                        await asyncio.sleep(2 ** (attempt - 1))
                        continue

                    return data

                except httpx.TimeoutException:
                    logger.warning(
                        f"Timeout on {method} (attempt {attempt}/{retries})"
                    )
                except httpx.HTTPStatusError as e:
                    logger.warning(
                        f"HTTP {e.response.status_code} on {method} "
                        f"(attempt {attempt}/{retries})"
                    )
                    # Don't retry on 4xx (client errors) - our request is wrong
                    if 400 <= e.response.status_code < 500:
                        return None
                except Exception as e:
                    logger.error(
                        f"Unexpected error on {method}: {str(e)} "
                        f"(attempt {attempt}/{retries})"
                    )

                # Exponential backoff before retry
                # attempt 1 → wait 1s, attempt 2 → wait 2s, attempt 3 → wait 4s
                if attempt < retries:
                    backoff = 2 ** (attempt - 1)
                    logger.info(f"Retrying in {backoff}s...")
                    await asyncio.sleep(backoff)

        logger.error(f"All {retries} retries failed for {method}")
        return None

    # ============================================
    # Public API Methods
    # ============================================
    # Each method below calls _make_request and then
    # NORMALIZES the response into a clean format.
    # Last.fm's JSON structure is inconsistent and deeply nested.
    # These methods flatten it into something our code can use.

    async def get_top_tracks(
        self, limit: int = 50, page: int = 1
    ) -> list[dict]:
        """
        Fetch globally popular tracks from Last.fm charts.
        
        This is our PRIMARY seed data source. We start with popular
        tracks because they have the most metadata (tags, play counts,
        listener counts) and are most likely to exist in FMA/MusicBrainz
        for cross-referencing.
        
        Returns a list of normalized track dicts:
        [
            {
                "title": "Creep",
                "artist": "Radiohead", 
                "playcount": 12345678,
                "listeners": 2345678,
                "url": "https://www.last.fm/music/Radiohead/_/Creep"
            },
            ...
        ]
        """
        data = await self._make_request(
            "chart.getTopTracks",
            {"limit": str(limit), "page": str(page)},
        )
        if not data:
            return []

        # Navigate Last.fm's nested JSON structure
        # Response shape: {"tracks": {"track": [...]}}
        tracks_data = data.get("tracks", {}).get("track", [])

        # Normalize into clean dicts
        tracks = []
        for t in tracks_data:
            tracks.append({
                "title": t.get("name", ""),
                "artist": t.get("artist", {}).get("name", "")
                if isinstance(t.get("artist"), dict)
                else t.get("artist", ""),
                "playcount": int(t.get("playcount", 0)),
                "listeners": int(t.get("listeners", 0)),
                "url": t.get("url", ""),
            })
            # WHY the isinstance check on "artist"?
            # Last.fm is inconsistent. In some endpoints, artist is a string.
            # In others, it's an object {"name": "Radiohead", "mbid": "..."}.
            # Defensive coding like this prevents crashes from bad API data.
            # This is the kind of robustness Google expects.

        return tracks

    async def get_top_tags(self) -> list[dict]:
        """
        Fetch the most popular tags on Last.fm.
        
        Tags are user-generated labels like "rock", "chill", "workout",
        "melancholy", "happy". These are GOLD for mood-based recommendations
        because they represent how real humans categorize music by feeling.
        
        We use these tags to seed our catalog with mood-diverse tracks.
        """
        data = await self._make_request("tag.getTopTags")
        if not data:
            return []

        tags_data = data.get("toptags", {}).get("tag", [])
        return [
            {
                "name": tag.get("name", ""),
                "count": int(tag.get("count", 0)),
                "url": tag.get("url", ""),
            }
            for tag in tags_data
        ]

    async def get_tracks_by_tag(
        self, tag: str, limit: int = 50, page: int = 1
    ) -> list[dict]:
        """
        Fetch top tracks for a specific tag (e.g., "chill", "workout").
        
        This is how we build mood-diverse data. Instead of just fetching
        globally popular tracks (which skew toward pop/rock), we fetch
        tracks for specific mood-related tags to ensure our recommendation
        engine has coverage across emotional categories.
        """
        data = await self._make_request(
            "tag.getTopTracks",
            {"tag": tag, "limit": str(limit), "page": str(page)},
        )
        if not data:
            return []

        tracks_data = data.get("tracks", {}).get("track", [])
        tracks = []
        for t in tracks_data:
            tracks.append({
                "title": t.get("name", ""),
                "artist": t.get("artist", {}).get("name", "")
                if isinstance(t.get("artist"), dict)
                else t.get("artist", ""),
                "url": t.get("url", ""),
                "tag": tag,  # Store which tag this track came from
            })
        return tracks

    async def get_track_info(
        self, artist: str, track: str
    ) -> Optional[dict]:
        """
        Fetch detailed info for a specific track.
        
        Returns enriched metadata: duration, play count, tags,
        album name, and MusicBrainz ID (for cross-referencing).
        
        We call this AFTER initial seeding to enrich tracks
        with additional metadata that the chart/tag endpoints don't provide.
        """
        data = await self._make_request(
            "track.getInfo",
            {"artist": artist, "track": track, "autocorrect": "1"},
            # autocorrect=1: Last.fm fixes minor spelling errors.
            # "Radiohaed" → "Radiohead". Reduces duplicate entries.
        )
        if not data:
            return None

        track_data = data.get("track", {})
        if not track_data:
            return None

        # Extract tags (list of tag names)
        tags = []
        tag_data = track_data.get("toptags", {}).get("tag", [])
        if isinstance(tag_data, list):
            tags = [t.get("name", "") for t in tag_data if t.get("name")]
        elif isinstance(tag_data, dict):
            # Single tag comes as a dict, not a list (Last.fm quirk)
            tags = [tag_data.get("name", "")] if tag_data.get("name") else []

        return {
            "title": track_data.get("name", ""),
            "artist": track_data.get("artist", {}).get("name", ""),
            "album": track_data.get("album", {}).get("title", "")
            if track_data.get("album")
            else None,
            "duration_seconds": int(track_data.get("duration", 0)) // 1000
            if track_data.get("duration")
            else None,
            # Duration comes in milliseconds, we store in seconds
            "playcount": int(track_data.get("playcount", 0)),
            "listeners": int(track_data.get("listeners", 0)),
            "tags": tags,
            "musicbrainz_id": track_data.get("mbid") or None,
            # mbid can be empty string "", we normalize to None
            "url": track_data.get("url", ""),
        }

    async def get_similar_tracks(
        self, artist: str, track: str, limit: int = 20
    ) -> list[dict]:
        """
        Fetch tracks similar to a given track.
        
        This is COLLABORATIVE FILTERING data from Last.fm.
        "Users who listened to X also listened to Y."
        
        We'll use this later to build our recommendation graph.
        For now, we ingest it as additional catalog entries with
        a "similar_to" relationship.
        """
        data = await self._make_request(
            "track.getSimilar",
            {
                "artist": artist,
                "track": track,
                "limit": str(limit),
                "autocorrect": "1",
            },
        )
        if not data:
            return []

        similar_data = data.get("similartracks", {}).get("track", [])
        tracks = []
        for t in similar_data:
            tracks.append({
                "title": t.get("name", ""),
                "artist": t.get("artist", {}).get("name", "")
                if isinstance(t.get("artist"), dict)
                else t.get("artist", ""),
                "match_score": float(t.get("match", 0)),
                # match_score: 0.0 to 1.0, how similar Last.fm thinks it is
                "url": t.get("url", ""),
            })
        return tracks
