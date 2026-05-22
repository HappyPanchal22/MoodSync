// src/api/listening.ts
import apiClient from './client'
import type { PlayEventResponse } from '../types'

export const listeningApi = {
  recordPlay: async (
    songId: string,
    mood = 'unknown',
    source = 'browse'
  ): Promise<PlayEventResponse> => {
    const response = await apiClient.post('/api/listening/play', {
      song_id: songId,
      mood,
      source,
    })
    return response.data
  },
}
