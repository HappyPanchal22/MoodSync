// src/types/index.ts
// These interfaces mirror the Pydantic schemas in your FastAPI backend.
// TypeScript uses these to catch errors at compile time — if your backend
// changes a field name, TypeScript will tell you every place that breaks.

export interface Song {
  id: string
  title: string
  artist: string
  album: string | null
  genre: string | null
  tags: string[]
  duration_seconds: number | null
  popularity_score: number
  lastfm_url: string | null
  musicbrainz_id: string | null
  created_at: string
  updated_at: string
}

export interface SongListResponse {
  total: number
  limit: number
  offset: number
  songs: Song[]
}

export interface User {
  id: string
  email: string
  username: string
  display_name: string | null
  is_active: boolean
  created_at: string
}

export interface TokenResponse {
  access_token: string
  token_type: string
  user: User
}

export interface LoginRequest {
  email: string
  password: string
}

export interface RegisterRequest {
  email: string
  username: string
  password: string
  display_name?: string
}

export interface PlayEventResponse {
  status: string
  task_id: string
  message: string
}

export interface ApiError {
  detail: string
}
