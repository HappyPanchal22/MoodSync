// src/api/auth.ts
import apiClient from './client'
import type { LoginRequest, RegisterRequest, TokenResponse } from '../types'

export const authApi = {
  login: async (data: LoginRequest): Promise<TokenResponse> => {
    const response = await apiClient.post('/api/auth/login', data)
    return response.data
  },

  register: async (data: RegisterRequest): Promise<TokenResponse> => {
    const response = await apiClient.post('/api/auth/register', data)
    return response.data
  },
}
