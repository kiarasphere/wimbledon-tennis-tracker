import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import {
  PREFERENCES_STORAGE_KEY,
  applyTheme,
  bootstrapPreferences,
  clearPreferences,
  DEFAULT_PREFERENCES,
  landingPath,
  loadPreferences,
  savePreferences,
} from './preferences'

describe('preferences', () => {
  beforeEach(() => {
    localStorage.clear()
    document.documentElement.removeAttribute('data-theme')
  })

  afterEach(() => {
    localStorage.clear()
    document.documentElement.removeAttribute('data-theme')
  })

  it('returns documented defaults when nothing is stored', () => {
    expect(loadPreferences()).toEqual(DEFAULT_PREFERENCES)
    expect(DEFAULT_PREFERENCES).toEqual({ theme: 'wimbledon', defaultLanding: 'atp' })
  })

  it('persists and restores preferences from localStorage', () => {
    savePreferences({ theme: 'us-open', defaultLanding: 'wta' })
    expect(localStorage.getItem(PREFERENCES_STORAGE_KEY)).toContain('us-open')
    expect(loadPreferences()).toEqual({ theme: 'us-open', defaultLanding: 'wta' })
  })

  it('falls back to defaults for invalid stored values', () => {
    localStorage.setItem(PREFERENCES_STORAGE_KEY, '{"theme":"neon","defaultLanding":"mixed"}')
    expect(loadPreferences()).toEqual(DEFAULT_PREFERENCES)
  })

  it('clears preferences so defaults are restored', () => {
    savePreferences({ theme: 'us-open', defaultLanding: 'wta' })
    clearPreferences()
    expect(localStorage.getItem(PREFERENCES_STORAGE_KEY)).toBeNull()
    expect(loadPreferences()).toEqual(DEFAULT_PREFERENCES)
  })

  it('applies theme on the document root', () => {
    applyTheme('us-open')
    expect(document.documentElement.getAttribute('data-theme')).toBe('us-open')
  })

  it('bootstraps theme from storage before render', () => {
    savePreferences({ theme: 'us-open', defaultLanding: 'atp' })
    const prefs = bootstrapPreferences()
    expect(prefs.theme).toBe('us-open')
    expect(document.documentElement.getAttribute('data-theme')).toBe('us-open')
  })

  it('maps landing tour to route paths', () => {
    expect(landingPath('atp')).toBe('/atp')
    expect(landingPath('wta')).toBe('/wta')
  })
})
