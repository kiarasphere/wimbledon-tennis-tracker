import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it } from 'vitest'
import App from '../App'
import {
  DEFAULT_PREFERENCES,
  PREFERENCES_STORAGE_KEY,
  savePreferences,
} from '../preferences'

function renderSettings() {
  return render(
    <MemoryRouter initialEntries={['/settings']}>
      <App />
    </MemoryRouter>,
  )
}

describe('Settings', () => {
  beforeEach(() => {
    localStorage.clear()
    document.documentElement.removeAttribute('data-theme')
  })

  it('lets the user select theme and default landing tour', async () => {
    const user = userEvent.setup()
    renderSettings()

    expect(screen.getByRole('heading', { name: 'Settings' })).toBeInTheDocument()

    await user.click(screen.getByRole('radio', { name: /US Open blue/i }))
    expect(document.documentElement.getAttribute('data-theme')).toBe('us-open')
    expect(JSON.parse(localStorage.getItem(PREFERENCES_STORAGE_KEY) ?? '{}')).toMatchObject({
      theme: 'us-open',
    })

    await user.click(screen.getByRole('radio', { name: /^WTA/i }))
    expect(JSON.parse(localStorage.getItem(PREFERENCES_STORAGE_KEY) ?? '{}')).toMatchObject({
      theme: 'us-open',
      defaultLanding: 'wta',
    })
  })

  it('resets preferences to documented defaults', async () => {
    const user = userEvent.setup()
    savePreferences({ theme: 'us-open', defaultLanding: 'wta' })
    renderSettings()

    expect(document.documentElement.getAttribute('data-theme')).toBe('us-open')

    await user.click(screen.getByRole('button', { name: 'Reset to defaults' }))

    expect(document.documentElement.getAttribute('data-theme')).toBe('wimbledon')
    expect(localStorage.getItem(PREFERENCES_STORAGE_KEY)).toBeNull()
    expect(screen.getByRole('radio', { name: /Wimbledon green/i })).toHaveAttribute(
      'aria-checked',
      'true',
    )
    expect(screen.getByRole('radio', { name: /^ATP/i })).toHaveAttribute('aria-checked', 'true')
    expect(DEFAULT_PREFERENCES).toEqual({ theme: 'wimbledon', defaultLanding: 'atp' })
  })
})
