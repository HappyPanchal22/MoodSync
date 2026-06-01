// src/pages/Home.tsx
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { songsApi } from '../api/songs'
import { recommendationsApi } from '../api/recommendations'
import { SongCard } from '../components/SongCard'
import type { User } from '../types'

interface HomeProps {
  user: User | null
}

export const Home = ({ user }: HomeProps) => {
  const navigate = useNavigate()
  const [mood, setMood] = useState('')
  const [submittedMood, setSubmittedMood] = useState('')
  const [offset, setOffset] = useState(0)

  // Catalog query — always available, shows all songs
  const catalogQuery = useQuery({
    queryKey: ['songs', offset],
    queryFn: () => songsApi.list(20, offset),
    enabled: !submittedMood, // only run when NOT showing recommendations
  })

  // Recommendations query — only runs when a mood is submitted
  const recsQuery = useQuery({
    queryKey: ['recommendations', submittedMood],
    queryFn: () => recommendationsApi.getByMood(submittedMood, 20),
    enabled: !!submittedMood && !!user, // only when mood submitted AND logged in
  })

  const handleMoodSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!mood.trim()) return

    // Require login for recommendations (our product decision)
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

  // Decide which data to show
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

  return (
    <div className="min-h-screen bg-black text-white">
      {/* Hero Section */}
      <div className="relative pt-32 pb-20 px-6 text-center overflow-hidden">
        <div className="absolute inset-0 overflow-hidden pointer-events-none">
          <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-purple-900/20 rounded-full blur-3xl" />
        </div>

        <div className="relative max-w-3xl mx-auto">
          <p className="text-white/40 text-sm uppercase tracking-widest mb-4">
            Context-aware music
          </p>
          <h1 className="text-5xl md:text-7xl font-bold tracking-tight mb-6">
            Feel the music.
            <br />
            <span className="text-white/40">Not just hear it.</span>
          </h1>
          <p className="text-white/50 text-lg mb-12">
            Describe how you feel. Get songs that match your mood perfectly.
          </p>

          <form onSubmit={handleMoodSubmit} className="max-w-xl mx-auto">
            <div className="flex gap-3 bg-white/5 border border-white/10 rounded-2xl p-2">
              <input
                type="text"
                value={mood}
                onChange={(e) => setMood(e.target.value)}
                placeholder="just finished a workout, feeling pumped..."
                className="flex-1 bg-transparent text-white placeholder-white/30 px-4 py-3 text-sm outline-none"
              />
              <button
                type="submit"
                className="bg-white text-black px-6 py-3 rounded-xl text-sm font-semibold hover:bg-white/90 transition-colors shrink-0"
              >
                Find Music
              </button>
            </div>
          </form>

          {!user && (
            <p className="mt-4 text-white/30 text-sm">
              Log in to unlock mood-based recommendations
            </p>
          )}

          {showingRecs && (
            <div className="mt-6 flex items-center justify-center gap-3">
              <p className="text-white/60 text-sm">
                Matching mood:{' '}
                <span className="text-white font-medium">"{submittedMood}"</span>
                {moodLabel && (
                  <span className="ml-2 text-xs bg-purple-500/20 text-purple-300 px-2 py-1 rounded-full">
                    {moodLabel}
                  </span>
                )}
              </p>
              <button
                onClick={clearMood}
                className="text-white/40 hover:text-white text-sm underline"
              >
                Clear
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Song Grid */}
      <div className="max-w-6xl mx-auto px-6 pb-20">
        <div className="flex items-center justify-between mb-8">
          <div>
            <h2 className="text-xl font-semibold">
              {showingRecs ? 'Your mood matches' : 'Song Catalog'}
            </h2>
            {total > 0 && (
              <p className="text-white/40 text-sm mt-1">
                {showingRecs
                  ? `${total} songs matched to your mood`
                  : `${total.toLocaleString()} songs available`}
              </p>
            )}
          </div>
        </div>

        {isLoading && (
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-4">
            {Array.from({ length: 10 }).map((_, i) => (
              <div
                key={i}
                className="bg-white/5 rounded-2xl aspect-square animate-pulse"
              />
            ))}
          </div>
        )}

        {isError && (
          <div className="text-center py-20">
            <p className="text-white/40">
              {showingRecs
                ? 'Could not load recommendations. Please try again.'
                : 'Could not load songs. Make sure Docker is running.'}
            </p>
          </div>
        )}

        {!isLoading && !isError && songs.length > 0 && (
          <>
            <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-4">
              {songs.map((song, index) => (
                <div key={song.id} className="relative">
                  {showingRecs && index < 3 && (
                    <div className="absolute -top-2 -left-2 z-10 bg-purple-500 text-white text-xs font-bold w-6 h-6 rounded-full flex items-center justify-center">
                      {index + 1}
                    </div>
                  )}
                  <SongCard
                    song={song}
                    mood={submittedMood}
                    isLoggedIn={!!user}
                  />
                </div>
              ))}
            </div>

            {/* Pagination only for catalog, not recommendations */}
            {!showingRecs && (
              <div className="flex items-center justify-center gap-4 mt-12">
                <button
                  onClick={() => setOffset(Math.max(0, offset - 20))}
                  disabled={offset === 0}
                  className="px-6 py-3 bg-white/5 hover:bg-white/10 border border-white/10 rounded-xl text-sm disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                >
                  Previous
                </button>
                <span className="text-white/40 text-sm">
                  {Math.floor(offset / 20) + 1} / {Math.ceil(total / 20)}
                </span>
                <button
                  onClick={() => setOffset(offset + 20)}
                  disabled={offset + 20 >= total}
                  className="px-6 py-3 bg-white/5 hover:bg-white/10 border border-white/10 rounded-xl text-sm disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                >
                  Next
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
