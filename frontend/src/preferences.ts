export const PREFERENCES_STORAGE_KEY = 'tennis-tracker:preferences'

export type ThemeId = 'wimbledon' | 'us-open'
export type LandingTour = 'atp' | 'wta'

export type Preferences = {
  theme: ThemeId
  defaultLanding: LandingTour
}

export const DEFAULT_PREFERENCES: Preferences = {
  theme: 'wimbledon',
  defaultLanding: 'atp',
}

export function isThemeId(value: unknown): value is ThemeId {
  return value === 'wimbledon' || value === 'us-open'
}

export function isLandingTour(value: unknown): value is LandingTour {
  return value === 'atp' || value === 'wta'
}

export function loadPreferences(): Preferences {
  try {
    const raw = localStorage.getItem(PREFERENCES_STORAGE_KEY)
    if (!raw) {
      return { ...DEFAULT_PREFERENCES }
    }
    const parsed = JSON.parse(raw) as Partial<Preferences>
    return {
      theme: isThemeId(parsed.theme) ? parsed.theme : DEFAULT_PREFERENCES.theme,
      defaultLanding: isLandingTour(parsed.defaultLanding)
        ? parsed.defaultLanding
        : DEFAULT_PREFERENCES.defaultLanding,
    }
  } catch {
    return { ...DEFAULT_PREFERENCES }
  }
}

export function savePreferences(prefs: Preferences): void {
  localStorage.setItem(PREFERENCES_STORAGE_KEY, JSON.stringify(prefs))
}

export function clearPreferences(): void {
  localStorage.removeItem(PREFERENCES_STORAGE_KEY)
}

export function applyTheme(theme: ThemeId): void {
  document.documentElement.setAttribute('data-theme', theme)
}

export function landingPath(tour: LandingTour): string {
  return tour === 'wta' ? '/wta' : '/atp'
}

/** Apply stored theme before first paint to avoid a flash of the wrong palette. */
export function bootstrapPreferences(): Preferences {
  const prefs = loadPreferences()
  applyTheme(prefs.theme)
  return prefs
}
