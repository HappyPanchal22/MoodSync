// src/hooks/useAuth.ts
// Custom hook that manages authentication state.
// Any component can call useAuth() to get the current user
// or check if the user is logged in.

import { useState, useCallback } from 'react'
import type { User, TokenResponse } from '../types'

export const useAuth = () => {
  const [user, setUser] = useState<User | null>(() => {
    // Initialize from localStorage so state persists on page refresh
    const stored = localStorage.getItem('user')
    return stored ? JSON.parse(stored) : null
  })

  const login = useCallback((data: TokenResponse) => {
    localStorage.setItem('access_token', data.access_token)
    localStorage.setItem('user', JSON.stringify(data.user))
    setUser(data.user)
  }, [])

  const logout = useCallback(() => {
    localStorage.removeItem('access_token')
    localStorage.removeItem('user')
    setUser(null)
  }, [])

  return {
    user,
    isLoggedIn: !!user,
    login,
    logout,
  }
}
