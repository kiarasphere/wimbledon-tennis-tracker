import { usePreferences } from '../preferences-context'
import type { LandingTour, ThemeId } from '../preferences'

const THEME_OPTIONS: { id: ThemeId; label: string; description: string }[] = [
  {
    id: 'wimbledon',
    label: 'Wimbledon green',
    description: 'Grass-court greens (default)',
  },
  {
    id: 'us-open',
    label: 'US Open blue',
    description: 'Hard-court navy and blue accents',
  },
]

const LANDING_OPTIONS: { id: LandingTour; label: string; description: string }[] = [
  {
    id: 'atp',
    label: 'ATP',
    description: 'Open on men’s rankings',
  },
  {
    id: 'wta',
    label: 'WTA',
    description: 'Open on women’s rankings',
  },
]

export function Settings() {
  const { theme, defaultLanding, setTheme, setDefaultLanding, resetPreferences } = usePreferences()

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <p className="eyebrow">Preferences</p>
          <h1>Settings</h1>
          <p className="subtitle">Theme and default landing view for this device</p>
        </div>
      </header>

      <section className="settings-panel" aria-labelledby="theme-heading">
        <div className="settings-section-header">
          <h2 id="theme-heading">Theme</h2>
          <p>Applies across nav, surfaces, accents, and the brand mark.</p>
        </div>
        <div className="settings-option-grid" role="radiogroup" aria-labelledby="theme-heading">
          {THEME_OPTIONS.map((option) => {
            const selected = theme === option.id
            return (
              <button
                key={option.id}
                type="button"
                role="radio"
                aria-checked={selected}
                className={`settings-option${selected ? ' selected' : ''}`}
                onClick={() => setTheme(option.id)}
              >
                <span className={`theme-swatch theme-swatch-${option.id}`} aria-hidden="true" />
                <span className="settings-option-copy">
                  <span className="settings-option-label">{option.label}</span>
                  <span className="settings-option-desc">{option.description}</span>
                </span>
              </button>
            )
          })}
        </div>
      </section>

      <section className="settings-panel" aria-labelledby="landing-heading">
        <div className="settings-section-header">
          <h2 id="landing-heading">Default landing page</h2>
          <p>Where `/` sends you when you open the app.</p>
        </div>
        <div className="settings-option-grid" role="radiogroup" aria-labelledby="landing-heading">
          {LANDING_OPTIONS.map((option) => {
            const selected = defaultLanding === option.id
            return (
              <button
                key={option.id}
                type="button"
                role="radio"
                aria-checked={selected}
                className={`settings-option${selected ? ' selected' : ''}`}
                onClick={() => setDefaultLanding(option.id)}
              >
                <span className="settings-option-copy">
                  <span className="settings-option-label">{option.label}</span>
                  <span className="settings-option-desc">{option.description}</span>
                </span>
              </button>
            )
          })}
        </div>
      </section>

      <section className="settings-panel settings-reset" aria-labelledby="reset-heading">
        <div className="settings-section-header">
          <h2 id="reset-heading">Reset</h2>
          <p>Restore Wimbledon green theme and ATP as the default landing page.</p>
        </div>
        <button type="button" className="settings-reset-button" onClick={resetPreferences}>
          Reset to defaults
        </button>
      </section>
    </div>
  )
}
