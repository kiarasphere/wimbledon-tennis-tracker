import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import * as api from '../api'
import { NavSearch } from './NavSearch'

vi.mock('../api', () => ({
  searchDirectory: vi.fn(),
  isAbortError: (error: unknown) =>
    error instanceof DOMException
      ? error.name === 'AbortError'
      : error instanceof Error && error.name === 'AbortError',
}))

function renderSearch() {
  return render(
    <MemoryRouter initialEntries={['/atp']}>
      <NavSearch />
      <Routes>
        <Route path="/atp" element={<h1>ATP Rankings</h1>} />
        <Route path="/players/:playerId" element={<h1>Player profile</h1>} />
        <Route path="/wta" element={<h1>WTA Rankings</h1>} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('NavSearch', () => {
  beforeEach(() => {
    vi.mocked(api.searchDirectory).mockReset()
  })

  it('renders a search field in the top menu', () => {
    renderSearch()

    expect(screen.getByRole('combobox', { name: 'Search' })).toBeInTheDocument()
    expect(screen.getByPlaceholderText('Search players or pages')).toBeInTheDocument()
  })

  it('shows matching results after debounce and navigates on select', async () => {
    vi.mocked(api.searchDirectory).mockResolvedValue([
      {
        kind: 'player',
        id: 'atp-1',
        label: 'Jannik Sinner',
        detail: 'ATP #1 · ITA',
        href: '/players/1',
      },
    ])
    const user = userEvent.setup()
    renderSearch()

    await user.type(screen.getByRole('combobox', { name: 'Search' }), 'sinn')

    expect(await screen.findByRole('option', { name: /Jannik Sinner/ })).toBeInTheDocument()
    expect(api.searchDirectory).toHaveBeenCalledWith('sinn', expect.objectContaining({ signal: expect.any(AbortSignal) }))

    await user.click(screen.getByRole('option', { name: /Jannik Sinner/ }))
    expect(await screen.findByRole('heading', { name: 'Player profile' })).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Search' })).toHaveValue('')
  })

  it('shows an empty state when nothing matches', async () => {
    vi.mocked(api.searchDirectory).mockResolvedValue([])
    const user = userEvent.setup()
    renderSearch()

    await user.type(screen.getByRole('combobox', { name: 'Search' }), 'xyzzy')

    expect(await screen.findByRole('status')).toHaveTextContent('No matches for “xyzzy”')
  })
})
