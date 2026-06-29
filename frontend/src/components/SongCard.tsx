// src/components/SongCard.tsx
import { useState, useEffect } from 'react'
import { listeningApi } from '../api/listening'
import type { Song } from '../types'

interface SongCardProps {
  song: Song
  mood?: string
  isLoggedIn: boolean
  cardFrom?: string
  cardTo?: string
  accent?: string
}

// Simple in-memory cache so we don't re-fetch the same artwork during a session.
const artCache = new Map<string, string | null>()

export const SongCard = ({
  song,
  mood,
  isLoggedIn,
  cardFrom = 'rgba(124, 58, 237, 0.25)',
  cardTo = 'rgba(30, 27, 75, 0.4)',
  accent = '#a78bfa',
}: SongCardProps) => {
  const [playing, setPlaying] = useState(false)
  const [hovered, setHovered] = useState(false)
  const [artUrl, setArtUrl] = useState<string | null>(null)

  // Fetch album art from the free iTunes Search API (no key required).
  // We search by "artist title" and use the first result's artwork.
  // If nothing matches, we fall back to the gradient + music glyph.
  useEffect(() => {
    let cancelled = false
    const key = `${song.artist} ${song.title}`

    if (artCache.has(key)) {
      setArtUrl(artCache.get(key) ?? null)
      return
    }

    const fetchArt = async () => {
      try {
        const term = encodeURIComponent(key)
        const res = await fetch(
          `https://itunes.apple.com/search?term=${term}&entity=song&limit=1`
        )
        const data = await res.json()
        let url: string | null = null
        if (data.results && data.results.length > 0) {
          // iTunes returns a 100x100 image; request a larger version.
          url = data.results[0].artworkUrl100?.replace('100x100', '300x300') ?? null
        }
        artCache.set(key, url)
        if (!cancelled) setArtUrl(url)
      } catch {
        artCache.set(key, null)
      }
    }

    fetchArt()
    return () => {
      cancelled = true
    }
  }, [song.artist, song.title])

  const handlePlay = async () => {
    setPlaying(true)

    // Record the listening event in the background (async Celery task).
    if (isLoggedIn) {
      try {
        await listeningApi.play(song.id, mood)
      } catch {
        // Non-blocking — a failed log shouldn't break the experience.
      }
    }

    // Open the song on YouTube so the user can actually hear it.
    const query = encodeURIComponent(`${song.artist} ${song.title}`)
    window.open(`https://www.youtube.com/results?search_query=${query}`, '_blank')

    setTimeout(() => setPlaying(false), 1200)
  }

  const duration =
    song.duration_seconds && song.duration_seconds > 0
      ? `${Math.floor(song.duration_seconds / 60)}:${String(
          song.duration_seconds % 60
        ).padStart(2, '0')}`
      : null

  const tag = song.tags && song.tags.length > 0 ? song.tags[0] : null

  return (
    <div
      className="group cursor-pointer"
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      onClick={handlePlay}
    >
      {/* Album art */}
      <div
        className="relative aspect-square rounded-2xl overflow-hidden mb-3 transition-all duration-300 group-hover:scale-[1.03]"
        style={{
          background: `linear-gradient(145deg, ${cardFrom}, ${cardTo})`,
          boxShadow: hovered
            ? `0 12px 40px -12px ${accent}66`
            : '0 4px 20px -8px rgba(0,0,0,0.5)',
        }}
      >
        {/* Real album art if found */}
        {artUrl && (
          <img
            src={artUrl}
            alt={`${song.title} by ${song.artist}`}
            className="absolute inset-0 w-full h-full object-cover"
            loading="lazy"
          />
        )}

        {/* Fallback music glyph (shows when no art) */}
        {!artUrl && (
          <div className="absolute inset-0 flex items-center justify-center">
            <svg
              viewBox="0 0 24 24"
              className="w-1/3 h-1/3"
              style={{ opacity: 0.4, color: 'white' }}
              fill="currentColor"
            >
              <path d="M9 18V5l12-2v13" />
              <circle cx="6" cy="18" r="3" />
              <circle cx="18" cy="16" r="3" />
            </svg>
          </div>
        )}

        {/* Play overlay on hover */}
        <div
          className="absolute inset-0 flex items-center justify-center transition-opacity duration-300"
          style={{
            opacity: hovered ? 1 : 0,
            background: hovered ? 'rgba(0,0,0,0.35)' : 'transparent',
          }}
        >
          <div
            className="w-12 h-12 rounded-full flex items-center justify-center backdrop-blur-md"
            style={{ background: `${accent}E6` }}
          >
            {playing ? (
              <svg className="w-5 h-5 text-black" viewBox="0 0 24 24" fill="currentColor">
                <rect x="6" y="5" width="4" height="14" rx="1" />
                <rect x="14" y="5" width="4" height="14" rx="1" />
              </svg>
            ) : (
              <svg className="w-5 h-5 text-black ml-0.5" viewBox="0 0 24 24" fill="currentColor">
                <path d="M8 5v14l11-7z" />
              </svg>
            )}
          </div>
        </div>

        {/* Tag pill */}
        {tag && (
          <span
            className="absolute bottom-2 right-2 text-[10px] font-medium px-2 py-0.5 rounded-full backdrop-blur-md capitalize"
            style={{ background: 'rgba(0,0,0,0.5)', color: 'rgba(255,255,255,0.9)' }}
          >
            {tag}
          </span>
        )}
      </div>

      {/* Meta */}
      <div className="px-0.5">
        <h3 className="text-sm font-semibold text-white truncate leading-tight">
          {song.title}
        </h3>
        <p className="text-xs text-white/45 truncate mt-0.5">{song.artist}</p>
        <div className="flex items-center justify-between mt-1.5">
          {song.album ? (
            <span className="text-[11px] text-white/30 truncate max-w-[70%]">
              {song.album}
            </span>
          ) : (
            <span />
          )}
          {duration && (
            <span className="text-[11px] text-white/30 tabular-nums shrink-0">
              {duration}
            </span>
          )}
        </div>
      </div>
    </div>
  )
}
