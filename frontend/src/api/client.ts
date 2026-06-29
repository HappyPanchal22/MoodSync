// src/api/client.ts
// Central axios instance. Every API call goes through here.
// The interceptor automatically adds the JWT token to every request
// so individual API functions don't need to think about auth.

import axios from 'axios'

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor — runs before every request
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Response interceptor — runs after every response
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    // If token expired or invalid, clear storage and redirect to login
    if (error.response?.status === 401) {
      localStorage.removeItem('access_token')
      localStorage.removeItem('user')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

export default apiClient
