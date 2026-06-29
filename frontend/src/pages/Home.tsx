// src/pages/Home.tsx
import { useState, useEffect } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { songsApi } from '../api/songs'
import { recommendationsApi } from '../api/recommendations'
import { SongCard } from '../components/SongCard'
import { Navbar } from '../components/Navbar'
import { getMoodTheme, DEFAULT_THEME } from '../lib/moodThemes'
import type { User } from '../types'

interface HomeProps {
  user: User | null
  onLogout: () => void
}

// Rotating example prompts shown beneath the input as a hint.
const EXAMPLE_HINTS = [
  'rainy night, need to focus',
  'just finished a workout, feeling pumped',
  'missing someone tonight',
  'sunny morning, feeling great',
  'late night deep work session',
]

export const Home = ({ user, onLogout }: HomeProps) => {
  const navigate = useNavigate()
  const [mood, setMood] = useState('')
  const [submittedMood, setSubmittedMood] = useState('')
  const [offset, setOffset] = useState(0)
  const [hintIndex, setHintIndex] = useState(0)

  // Rotate the "try:" hint every few seconds while idle.
  useEffect(() => {
    if (mood || submittedMood) return
    const id = setInterval(() => {
      setHintIndex((i) => (i + 1) % EXAMPLE_HINTS.length)
    }, 3200)
    return () => clearInterval(id)
  }, [mood, submittedMood])

  const catalogQuery = useQuery({
    queryKey: ['songs', offset],
    queryFn: () => songsApi.list(20, offset),
    enabled: !submittedMood,
  })

  const recsQuery = useQuery({
    queryKey: ['recommendations', submittedMood],
    queryFn: () => recommendationsApi.getByMood(submittedMood, 20),
    enabled: !!submittedMood && !!user,
  })

  const handleMoodSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!mood.trim()) return
    if (!user) {
      navigate('/login')
      return
    }
    setSubmittedMood(mood)
  }

  const clearMood = () => {
    setSubmittedMood('')
    setMood('')
  }

  // Open all current recommendations as a YouTube queue.
  // YouTube has no public "create playlist from search" URL, so we open
  // the first song as a search and queue the rest — the most reliable
  // no-auth approach. Opens in a new tab so MoodSync stays open.
  const playAllOnYouTube = () => {
    if (songs.length === 0) return
    // Build a single search query from the top tracks; YouTube will
    // surface a mix/playlist for the mood. We lead with the mood label
    // so YouTube tends to offer a themed mix.
    const lead = moodLabel ? `${moodLabel} playlist` : 'playlist'
    const topTracks = songs
      .slice(0, 5)
      .map((s) => `${s.artist} ${s.title}`)
      .join(' ')
    const query = encodeURIComponent(`${lead} ${topTracks}`)
    window.open(
      `https://www.youtube.com/results?search_query=${query}`,
      '_blank'
    )
  }

  const showingRecs = !!submittedMood
  const isLoading = showingRecs ? recsQuery.isLoading : catalogQuery.isLoading
  const isError = showingRecs ? recsQuery.isError : catalogQuery.isError

  const songs = showingRecs
    ? recsQuery.data?.songs ?? []
    : catalogQuery.data?.songs ?? []

  const total = showingRecs
    ? recsQuery.data?.total ?? 0
    : catalogQuery.data?.total ?? 0

  const moodLabel = recsQuery.data?.mood_label
  const theme = showingRecs && moodLabel ? getMoodTheme(moodLabel) : DEFAULT_THEME

  return (
    <div
      className="min-h-screen bg-[#08070c] text-white transition-[background-image] duration-1000"
      style={{
        backgroundImage: `radial-gradient(120% 70% at 50% -5%, ${theme.glow} 0%, transparent 55%)`,
        fontFamily: "'Instrument Sans', -apple-system, sans-serif",
      }}
    >
      <Navbar user={user} onLogout={onLogout} theme={theme} />

      {/* ---------- Hero ---------- */}
      <div className="relative min-h-[82vh] flex flex-col items-center justify-center px-7 text-center overflow-hidden">
        <div className="absolute inset-0 pointer-events-none overflow-hidden">
          <div
            className="absolute -top-20 left-1/2 -translate-x-1/2 w-[760px] h-[620px] rounded-full blur-[130px] transition-all duration-1000"
            style={{ background: theme.glow }}
          />
          <div
            className="absolute inset-0 opacity-40"
            style={{
              backgroundImage:
                'radial-gradient(circle at 1px 1px, rgba(255,255,255,0.06) 1px, transparent 0)',
              backgroundSize: '40px 40px',
            }}
          />
        </div>

        <div className="relative max-w-[760px] mx-auto">
          <p
            className="text-xs uppercase tracking-[0.32em] mb-5 font-semibold transition-colors duration-700"
            style={{ color: theme.label }}
          >
            Context-aware music engine
          </p>

          <h1
            className="font-extrabold tracking-tight mb-5 leading-[0.92] text-5xl md:text-7xl"
            style={{ fontFamily: "'Sora', sans-serif" }}
          >
            <span className="block">Feel the music.</span>
            <span
              className="block transition-colors duration-700"
              style={{ color: theme.accent }}
            >
              Don't just hear it.
            </span>
          </h1>

          <p className="text-white/50 text-base md:text-lg mb-9">
            Type a feeling.{' '}
            <b
              className="font-semibold transition-colors duration-700"
              style={{ color: theme.label }}
            >
              MoodSync
            </b>{' '}
            finds the songs that fit.
          </p>

          <form onSubmit={handleMoodSubmit} className="max-w-[580px] mx-auto">
            <div
              className="flex gap-2 p-2 rounded-[18px] border backdrop-blur-sm transition-all duration-500"
              style={{
                borderColor: `${theme.accent}33`,
                background: 'rgba(255,255,255,0.04)',
                boxShadow: `0 0 44px -14px ${theme.glow}`,
              }}
            >
              <input
                type="text"
                value={mood}
                onChange={(e) => setMood(e.target.value)}
                placeholder="just finished a workout, feeling pumped"
                className="flex-1 bg-transparent text-white placeholder-white/30 px-4 py-3 text-sm md:text-base outline-none"
              />
              <button
                type="submit"
                className="px-6 py-3 rounded-xl text-sm font-semibold shrink-0 text-black transition-all duration-500 hover:scale-[1.03] active:scale-95"
                style={{ background: theme.accent }}
              >
                Find Music
              </button>
            </div>
          </form>

          {!submittedMood && (
            <p className="mt-4 text-sm text-white/35">
              try:{' '}
              <span
                className="transition-colors duration-700"
                style={{ color: theme.label }}
              >
                {EXAMPLE_HINTS[hintIndex]}
              </span>
            </p>
          )}

          {!user && !submittedMood && (
            <p className="mt-2 text-white/25 text-xs">
              Log in to unlock mood-based recommendations
            </p>
          )}

          {showingRecs && (
            <div className="mt-7 flex items-center justify-center gap-3 flex-wrap animate-[fadeIn_0.6s_ease]">
              <span className="text-white/50 text-sm">Reading mood:</span>
              <span className="text-white/90 text-sm font-medium">
                &ldquo;{submittedMood}&rdquo;
              </span>
              {moodLabel && (
                <span
                  className="text-xs font-semibold px-3 py-1 rounded-full transition-colors duration-700 capitalize"
                  style={{ background: theme.accentSoft, color: theme.label }}
                >
                  {moodLabel}
                </span>
              )}
              <button
                onClick={clearMood}
                className="text-white/40 hover:text-white/80 text-sm underline underline-offset-4 transition-colors"
              >
                clear
              </button>
            </div>
          )}
        </div>
      </div>

      {/* ---------- Song grid ---------- */}
      <div className="max-w-[1140px] mx-auto px-7 pb-24">
        <div className="flex items-end justify-between mb-7">
          <div>
            <h2
              className="text-lg font-semibold tracking-tight"
              style={{ fontFamily: "'Sora', sans-serif" }}
            >
              {showingRecs ? 'Your mood matches' : 'Explore the catalog'}
            </h2>
            {total > 0 && (
              <p className="text-white/35 text-sm mt-1">
                {showingRecs
                  ? 'Ranked by how well they fit'
                  : `${total.toLocaleString()} songs to explore`}
              </p>
            )}
          </div>

          {/* Play all on YouTube — only when showing mood recommendations */}
          {showingRecs && songs.length > 0 && (
            <button
              onClick={playAllOnYouTube}
              className="flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold text-black shrink-0 transition-all duration-500 hover:scale-[1.03] active:scale-95"
              style={{ background: theme.accent }}
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
                <path d="M8 5v14l11-7z" />
              </svg>
              Play all on YouTube
            </button>
          )}
        </div>

        {isLoading && (
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-[18px]">
            {Array.from({ length: 10 }).map((_, i) => (
              <div
                key={i}
                className="rounded-2xl aspect-square animate-pulse"
                style={{
                  background: 'rgba(255,255,255,0.04)',
                  animationDelay: `${i * 60}ms`,
                }}
              />
            ))}
          </div>
        )}

        {isError && (
          <div className="text-center py-24">
            <p className="text-white/40">
              {showingRecs
                ? 'Could not load recommendations. Please try again.'
                : 'Could not load songs. Make sure the server is running.'}
            </p>
          </div>
        )}

        {!isLoading && !isError && songs.length > 0 && (
          <>
            <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-[18px]">
              {songs.map((song, index) => (
                <div
                  key={song.id}
                  className="relative animate-[fadeUp_0.5s_ease_both]"
                  style={{ animationDelay: `${Math.min(index * 40, 600)}ms` }}
                >
                  {showingRecs && index < 3 && (
                    <div
                      className="absolute -top-2 -left-2 z-10 text-black text-xs font-bold w-7 h-7 rounded-full flex items-center justify-center shadow-lg transition-colors duration-700"
                      style={{ background: theme.accent }}
                    >
                      {index + 1}
                    </div>
                  )}
                  <SongCard
                    song={song}
                    mood={submittedMood}
                    isLoggedIn={!!user}
                    cardFrom={theme.cardFrom}
                    cardTo={theme.cardTo}
                    accent={theme.accent}
                  />
                </div>
              ))}
            </div>

            {!showingRecs && (
              <div className="flex items-center justify-center gap-4 mt-14">
                <button
                  onClick={() => setOffset(Math.max(0, offset - 20))}
                  disabled={offset === 0}
                  className="px-5 py-2.5 bg-white/5 hover:bg-white/10 border border-white/10 rounded-xl text-sm disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                >
                  Previous
                </button>
                <span className="text-white/40 text-sm tabular-nums">
                  {Math.floor(offset / 20) + 1} / {Math.ceil(total / 20)}
                </span>
                <button
                  onClick={() => setOffset(offset + 20)}
                  disabled={offset + 20 >= total}
                  className="px-5 py-2.5 bg-white/5 hover:bg-white/10 border border-white/10 rounded-xl text-sm disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                >
                  Next
                </button>
              </div>
            )}
          </>
        )}
      </div>

      <style>{`
        @keyframes fadeUp {
          from { opacity: 0; transform: translateY(12px); }
          to { opacity: 1; transform: translateY(0); }
        }
        @keyframes fadeIn {
          from { opacity: 0; }
          to { opacity: 1; }
        }
      `}</style>
    </div>
  )
}
