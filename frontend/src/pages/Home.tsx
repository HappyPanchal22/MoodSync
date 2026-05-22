// src/pages/Home.tsx
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { songsApi } from '../api/songs'
import { SongCard } from '../components/SongCard'
import type { User } from '../types'

interface HomeProps {
  user: User | null
}

export const Home = ({ user }: HomeProps) => {
  const [mood, setMood] = useState('')
  const [submittedMood, setSubmittedMood] = useState('')
  const [offset, setOffset] = useState(0)

  const { data, isLoading, isError } = useQuery({
    queryKey: ['songs', offset],
    queryFn: () => songsApi.list(20, offset),
  })

  const songs = data?.songs ?? []
  const total = data?.total ?? 0

  const handleMoodSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!mood.trim()) return
    setSubmittedMood(mood)
  }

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

          {submittedMood && (
            <p className="mt-4 text-white/40 text-sm">
              Showing songs for:{' '}
              <span className="text-white/70">"{submittedMood}"</span>
              <span className="text-white/30 ml-2">
                (ML recommendations coming Day 7)
              </span>
            </p>
          )}
        </div>
      </div>

      {/* Song Catalog */}
      <div className="max-w-6xl mx-auto px-6 pb-20">
        <div className="flex items-center justify-between mb-8">
          <div>
            <h2 className="text-xl font-semibold">
              {submittedMood ? 'Songs for your mood' : 'Song Catalog'}
            </h2>
            {total > 0 && (
              <p className="text-white/40 text-sm mt-1">
                {total.toLocaleString()} songs available
              </p>
            )}
          </div>

          {!user && (
            <p className="text-white/30 text-sm">
              Login to track listening history
            </p>
          )}
        </div>

        {isLoading && (
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-4">
            {Array.from({ length: 20 }).map((_, i) => (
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
              Could not load songs. Make sure Docker is running on port 8000.
            </p>
          </div>
        )}

        {songs.length > 0 && (
          <>
            <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-4">
              {songs.map((song) => (
                <SongCard
                  key={song.id}
                  song={song}
                  mood={submittedMood}
                  isLoggedIn={!!user}
                />
              ))}
            </div>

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
          </>
        )}
      </div>
    </div>
  )
}
