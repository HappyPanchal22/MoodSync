// src/lib/moodThemes.ts
//
// The mood theme system. Each mood label your backend can produce maps to a
// color palette. When the ML engine returns a mood_label, the whole UI shifts
// to the matching palette — the interface becomes a visual representation of
// the same mood data the recommendation engine uses.
//
// Every label in the backend's TAG_FEATURES (mood_classifier.py) has a theme
// here, so the UI always recolors — there is no silent fallback to default
// for a real detected mood.

export interface MoodTheme {
  name: string
  accent: string      // primary accent (buttons, badges, highlights)
  accentSoft: string  // soft accent (pill backgrounds)
  glow: string        // the large ambient glow behind the hero
  cardFrom: string    // gradient start on song-card fallback art
  cardTo: string      // gradient end
  label: string       // text tint for the mood label
}

// Neutral/default theme — used before any mood is detected, or for "unknown".
export const DEFAULT_THEME: MoodTheme = {
  name: 'default',
  accent: '#a78bfa',
  accentSoft: 'rgba(167, 139, 250, 0.15)',
  glow: 'rgba(91, 33, 182, 0.25)',
  cardFrom: 'rgba(124, 58, 237, 0.25)',
  cardTo: 'rgba(30, 27, 75, 0.4)',
  label: '#c4b5fd',
}

// A theme for every mood the backend can return.
// Color logic: warm/hot = high energy, cool = calm, bright = happy,
// muted/dark = sad, and genre moods get a fitting signature color.
export const MOOD_THEMES: Record<string, MoodTheme> = {
  // ---- High energy / hype ----
  energetic: {
    name: 'energetic', accent: '#fb923c', accentSoft: 'rgba(251,146,60,0.15)',
    glow: 'rgba(234,88,12,0.30)', cardFrom: 'rgba(249,115,22,0.30)', cardTo: 'rgba(124,45,18,0.40)', label: '#fdba74',
  },
  workout: {
    name: 'workout', accent: '#fb7185', accentSoft: 'rgba(251,113,133,0.15)',
    glow: 'rgba(244,63,94,0.30)', cardFrom: 'rgba(244,63,94,0.30)', cardTo: 'rgba(124,45,18,0.40)', label: '#fda4af',
  },
  party: {
    name: 'party', accent: '#e879f9', accentSoft: 'rgba(232,121,249,0.15)',
    glow: 'rgba(192,38,211,0.30)', cardFrom: 'rgba(217,70,239,0.28)', cardTo: 'rgba(86,28,135,0.42)', label: '#f0abfc',
  },
  upbeat: {
    name: 'upbeat', accent: '#facc15', accentSoft: 'rgba(250,204,21,0.15)',
    glow: 'rgba(202,138,4,0.28)', cardFrom: 'rgba(234,179,8,0.26)', cardTo: 'rgba(113,63,18,0.42)', label: '#fde047',
  },

  // ---- Calm / low energy ----
  chill: {
    name: 'chill', accent: '#2dd4bf', accentSoft: 'rgba(45,212,191,0.15)',
    glow: 'rgba(13,148,136,0.28)', cardFrom: 'rgba(20,184,166,0.25)', cardTo: 'rgba(19,78,74,0.40)', label: '#5eead4',
  },
  relax: {
    name: 'relax', accent: '#38bdf8', accentSoft: 'rgba(56,189,248,0.15)',
    glow: 'rgba(2,132,199,0.28)', cardFrom: 'rgba(14,165,233,0.25)', cardTo: 'rgba(12,74,110,0.40)', label: '#7dd3fc',
  },
  ambient: {
    name: 'ambient', accent: '#67e8f9', accentSoft: 'rgba(103,232,249,0.15)',
    glow: 'rgba(8,145,178,0.26)', cardFrom: 'rgba(34,211,238,0.22)', cardTo: 'rgba(22,78,99,0.42)', label: '#a5f3fc',
  },
  sleep: {
    name: 'sleep', accent: '#818cf8', accentSoft: 'rgba(129,140,248,0.15)',
    glow: 'rgba(55,48,163,0.28)', cardFrom: 'rgba(67,56,202,0.24)', cardTo: 'rgba(30,27,75,0.5)', label: '#a5b4fc',
  },

  // ---- Happy / bright ----
  happy: {
    name: 'happy', accent: '#fbbf24', accentSoft: 'rgba(251,191,36,0.15)',
    glow: 'rgba(217,119,6,0.28)', cardFrom: 'rgba(245,158,11,0.28)', cardTo: 'rgba(120,53,15,0.40)', label: '#fcd34d',
  },
  'feel good': {
    name: 'feel good', accent: '#fcd34d', accentSoft: 'rgba(252,211,77,0.15)',
    glow: 'rgba(234,179,8,0.26)', cardFrom: 'rgba(250,204,21,0.26)', cardTo: 'rgba(113,63,18,0.40)', label: '#fde68a',
  },
  summer: {
    name: 'summer', accent: '#fb923c', accentSoft: 'rgba(251,146,60,0.15)',
    glow: 'rgba(234,88,12,0.26)', cardFrom: 'rgba(251,146,60,0.26)', cardTo: 'rgba(124,45,18,0.40)', label: '#fed7aa',
  },

  // ---- Sad / melancholy / heartbreak ----
  sad: {
    name: 'sad', accent: '#818cf8', accentSoft: 'rgba(129,140,248,0.15)',
    glow: 'rgba(67,56,202,0.25)', cardFrom: 'rgba(79,70,229,0.22)', cardTo: 'rgba(30,27,75,0.45)', label: '#a5b4fc',
  },
  melancholy: {
    name: 'melancholy', accent: '#94a3b8', accentSoft: 'rgba(148,163,184,0.15)',
    glow: 'rgba(71,85,105,0.28)', cardFrom: 'rgba(100,116,139,0.22)', cardTo: 'rgba(30,41,59,0.5)', label: '#cbd5e1',
  },
  heartbreak: {
    name: 'heartbreak', accent: '#f43f5e', accentSoft: 'rgba(244,63,94,0.15)',
    glow: 'rgba(159,18,57,0.30)', cardFrom: 'rgba(190,18,60,0.26)', cardTo: 'rgba(76,5,25,0.5)', label: '#fda4af',
  },

  // ---- Focus / study ----
  focus: {
    name: 'focus', accent: '#4ade80', accentSoft: 'rgba(74,222,128,0.15)',
    glow: 'rgba(22,163,74,0.26)', cardFrom: 'rgba(34,197,94,0.24)', cardTo: 'rgba(20,83,45,0.42)', label: '#86efac',
  },
  study: {
    name: 'study', accent: '#34d399', accentSoft: 'rgba(52,211,153,0.15)',
    glow: 'rgba(5,150,105,0.26)', cardFrom: 'rgba(16,185,129,0.22)', cardTo: 'rgba(6,78,59,0.45)', label: '#6ee7b7',
  },
  instrumental: {
    name: 'instrumental', accent: '#a3e635', accentSoft: 'rgba(163,230,53,0.15)',
    glow: 'rgba(101,163,13,0.26)', cardFrom: 'rgba(132,204,22,0.22)', cardTo: 'rgba(54,83,20,0.45)', label: '#bef264',
  },

  // ---- Genres ----
  indie: {
    name: 'indie', accent: '#c084fc', accentSoft: 'rgba(192,132,252,0.15)',
    glow: 'rgba(126,34,206,0.26)', cardFrom: 'rgba(168,85,247,0.24)', cardTo: 'rgba(59,7,100,0.45)', label: '#d8b4fe',
  },
  electronic: {
    name: 'electronic', accent: '#22d3ee', accentSoft: 'rgba(34,211,238,0.15)',
    glow: 'rgba(8,145,178,0.30)', cardFrom: 'rgba(34,211,238,0.26)', cardTo: 'rgba(22,78,99,0.45)', label: '#67e8f9',
  },
  jazz: {
    name: 'jazz', accent: '#d6a85c', accentSoft: 'rgba(214,168,92,0.15)',
    glow: 'rgba(146,64,14,0.28)', cardFrom: 'rgba(180,120,50,0.24)', cardTo: 'rgba(67,42,12,0.5)', label: '#e3c08a',
  },
  classical: {
    name: 'classical', accent: '#d4b483', accentSoft: 'rgba(212,180,131,0.15)',
    glow: 'rgba(120,90,50,0.26)', cardFrom: 'rgba(168,130,80,0.22)', cardTo: 'rgba(50,38,22,0.5)', label: '#e6d2af',
  },
  'hip-hop': {
    name: 'hip-hop', accent: '#fbbf24', accentSoft: 'rgba(251,191,36,0.15)',
    glow: 'rgba(120,53,15,0.30)', cardFrom: 'rgba(217,119,6,0.26)', cardTo: 'rgba(41,37,36,0.55)', label: '#fcd34d',
  },
  rock: {
    name: 'rock', accent: '#ef4444', accentSoft: 'rgba(239,68,68,0.15)',
    glow: 'rgba(153,27,27,0.30)', cardFrom: 'rgba(185,28,28,0.26)', cardTo: 'rgba(41,37,36,0.55)', label: '#fca5a5',
  },
  rnb: {
    name: 'rnb', accent: '#f472b6', accentSoft: 'rgba(244,114,182,0.15)',
    glow: 'rgba(157,23,77,0.28)', cardFrom: 'rgba(219,39,119,0.26)', cardTo: 'rgba(80,7,36,0.5)', label: '#f9a8d4',
  },
  folk: {
    name: 'folk', accent: '#d9a066', accentSoft: 'rgba(217,160,102,0.15)',
    glow: 'rgba(120,70,30,0.26)', cardFrom: 'rgba(180,110,60,0.24)', cardTo: 'rgba(60,36,15,0.5)', label: '#e8c39e',
  },

  // ---- Romantic (KEYWORD_MAP maps "romantic" -> rnb, but if a label of
  // "romantic" ever surfaces, give it its own rose theme) ----
  romantic: {
    name: 'romantic', accent: '#f472b6', accentSoft: 'rgba(244,114,182,0.15)',
    glow: 'rgba(219,39,119,0.28)', cardFrom: 'rgba(236,72,153,0.28)', cardTo: 'rgba(112,26,117,0.40)', label: '#f9a8d4',
  },
}

// Look up a theme by mood label, falling back to default for "unknown"
// or anything unexpected. Case-insensitive.
export function getMoodTheme(moodLabel?: string | null): MoodTheme {
  if (!moodLabel) return DEFAULT_THEME
  const key = moodLabel.toLowerCase().trim()
  return MOOD_THEMES[key] ?? DEFAULT_THEME
}
