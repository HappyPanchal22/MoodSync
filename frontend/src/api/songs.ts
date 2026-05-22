// src/api/songs.ts
import apiClient from './client'
import type { Song, SongListResponse } from '../types'

export const songsApi = {
  list: async (limit = 20, offset = 0): Promise<SongListResponse> => {
    const response = await apiClient.get('/api/songs/', {
      params: { limit, offset },
    })
    return response.data
  },

  getById: async (id: string): Promise<Song> => {
    const response = await apiClient.get(`/api/songs/${id}`)
    return response.data
  },

  stats: async (): Promise<{ total_songs: number; message: string }> => {
    const response = await apiClient.get('/api/songs/stats')
    return response.data
  },
}
