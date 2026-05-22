// src/components/SongCard.tsx
import type { Song } from '../types'
import { listeningApi } from '../api/listening'

interface SongCardProps {
  song: Song
  mood?: string
  isLoggedIn: boolean
}

export const SongCard = ({ song, mood, isLoggedIn }: SongCardProps) => {
  const handlePlay = async () => {
    if (!isLoggedIn) return
    try {
      // Fire and forget — Celery handles the rest in background
      await listeningApi.recordPlay(song.id, mood || 'unknown', 'browse')
    } catch {
      // Silent fail — don't interrupt the user experience
    }
  }

  const formatDuration = (seconds: number | null) => {
    if (!seconds) return '--:--'
    const m = Math.floor(seconds / 60)
    const s = seconds % 60
    return `${m}:${s.toString().padStart(2, '0')}`
  }

  return (
    <div className="group bg-white/5 hover:bg-white/10 border border-white/10 hover:border-white/20 rounded-2xl p-5 transition-all duration-300 cursor-pointer">
      {/* Album art placeholder */}
      <div className="w-full aspect-square bg-gradient-to-br from-purple-900/50 to-pink-900/50 rounded-xl mb-4 flex items-center justify-center text-4xl">
        🎵
      </div>

      <div className="space-y-1">
        <h3 className="text-white font-semibold text-sm leading-tight line-clamp-2">
          {song.title}
        </h3>
        <p className="text-white/50 text-xs">{song.artist}</p>
        {song.album && (
          <p className="text-white/30 text-xs truncate">{song.album}</p>
        )}
      </div>

      <div className="mt-4 flex items-center justify-between">
        <span className="text-white/30 text-xs">
          {formatDuration(song.duration_seconds)}
        </span>

        <div className="flex items-center gap-2">
          {song.tags.slice(0, 1).map((tag) => (
            <span
              key={tag}
              className="text-xs bg-white/10 text-white/50 px-2 py-0.5 rounded-full"
            >
              {tag}
            </span>
          ))}

          {isLoggedIn && song.lastfm_url && (
            <a
              href={song.lastfm_url}
              target="_blank"
              rel="noopener noreferrer"
              onClick={handlePlay}
              className="opacity-0 group-hover:opacity-100 bg-white text-black text-xs px-3 py-1 rounded-full font-medium transition-all duration-200 hover:bg-white/90"
            >
              Play
            </a>
          )}
        </div>
      </div>
    </div>
  )
}
