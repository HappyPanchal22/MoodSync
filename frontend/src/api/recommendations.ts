// src/api/recommendations.ts
import apiClient from './client'
import type { Song } from '../types'

export interface RecommendationResponse {
  mood_text: string
  mood_label: string
  mood_vector: number[]
  songs: Song[]
  total: number
}

export const recommendationsApi = {
  getByMood: async (
    moodText: string,
    limit = 20
  ): Promise<RecommendationResponse> => {
    const response = await apiClient.post('/api/recommendations/', {
      mood_text: moodText,
      limit,
    })
    return response.data
  },
}
