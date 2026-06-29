// src/components/Navbar.tsx
import { Link, useNavigate } from 'react-router-dom'
import type { User } from '../types'
import type { MoodTheme } from '../lib/moodThemes'

interface NavbarProps {
  user: User | null
  onLogout: () => void
  theme: MoodTheme
}

export const Navbar = ({ user, onLogout, theme }: NavbarProps) => {
  const navigate = useNavigate()

  // Soundwave logo mark — five bars that tint to the active mood.
  const barHeights = [8, 16, 22, 14, 9]

  return (
    <nav className="sticky top-0 z-50 backdrop-blur-md">
      <div className="max-w-[1140px] mx-auto px-7 flex items-center justify-between py-4">
        {/* Logo */}
        <Link to="/" className="flex items-center gap-2.5 select-none">
          <span className="flex items-end gap-[2px] h-[22px]">
            {barHeights.map((h, i) => (
              <span
                key={i}
                className="block w-[3px] rounded-full transition-colors duration-700"
                style={{ height: `${h}px`, background: theme.accent }}
              />
            ))}
          </span>
          <span
            className="font-bold text-[19px] tracking-tight"
            style={{ fontFamily: "'Sora', sans-serif" }}
          >
            MoodSync
          </span>
        </Link>

        {/* Links */}
        <div className="flex items-center gap-7 text-sm">
          {user ? (
            <>
              <span className="text-white/55 hidden sm:inline">
                {user.username}
              </span>
              <button
                onClick={onLogout}
                className="text-white/55 hover:text-white transition-colors"
              >
                Log out
              </button>
            </>
          ) : (
            <>
              <Link
                to="/login"
                className="text-white/55 hover:text-white transition-colors hidden sm:inline"
              >
                Log in
              </Link>
              <button
                onClick={() => navigate('/register')}
                className="px-[18px] py-2 rounded-[10px] font-semibold text-black transition-all duration-500 hover:scale-[1.04]"
                style={{ background: theme.accent }}
              >
                Sign up
              </button>
            </>
          )}
        </div>
      </div>
    </nav>
  )
}
