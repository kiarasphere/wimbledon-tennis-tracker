import { useEffect, useState, type ReactNode } from 'react'
import { PreferencesContext } from './preferences-context'
import {
  applyTheme,
  clearPreferences,
  DEFAULT_PREFERENCES,
  loadPreferences,
  savePreferences,
  type LandingTour,
  type Preferences,
  type ThemeId,
} from './preferences'

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [prefs, setPrefs] = useState<Preferences>(() => loadPreferences())

  useEffect(() => {
    applyTheme(prefs.theme)
  }, [prefs.theme])

  const setTheme = (theme: ThemeId) => {
    setPrefs((current) => {
      const next = { ...current, theme }
      savePreferences(next)
      return next
    })
  }

  const setDefaultLanding = (defaultLanding: LandingTour) => {
    setPrefs((current) => {
      const next = { ...current, defaultLanding }
      savePreferences(next)
      return next
    })
  }

  const resetPreferences = () => {
    clearPreferences()
    setPrefs({ ...DEFAULT_PREFERENCES })
    applyTheme(DEFAULT_PREFERENCES.theme)
  }

  return (
    <PreferencesContext.Provider
      value={{
        ...prefs,
        setTheme,
        setDefaultLanding,
        resetPreferences,
      }}
    >
      {children}
    </PreferencesContext.Provider>
  )
}
