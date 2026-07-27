import { createContext, useContext } from 'react'
import type { LandingTour, Preferences, ThemeId } from './preferences'

export type PreferencesContextValue = Preferences & {
  setTheme: (theme: ThemeId) => void
  setDefaultLanding: (landing: LandingTour) => void
  resetPreferences: () => void
}

export const PreferencesContext = createContext<PreferencesContextValue | null>(null)

export function usePreferences(): PreferencesContextValue {
  const context = useContext(PreferencesContext)
  if (!context) {
    throw new Error('usePreferences must be used within PreferencesProvider')
  }
  return context
}
