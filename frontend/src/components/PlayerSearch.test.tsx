import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import * as api from '../api'
import { PlayerSearch } from './PlayerSearch'

vi.mock('../api', async () => {
  const actual = await vi.importActual<typeof import('../api')>('../api')
  return {
    ...actual,
    searchPlayers: vi.fn(),
  }
})

function renderSearch() {
  return render(
    <MemoryRouter initialEntries={['/atp']}>
      <PlayerSearch />
      <Routes>
        <Route path="/atp" element={<div>ATP page</div>} />
        <Route path="/players/:playerId" element={<div>Player profile</div>} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('PlayerSearch', () => {
  beforeEach(() => {
    vi.mocked(api.searchPlayers).mockResolvedValue([
      {
        player_id: 1,
        full_name: 'Jannik Sinner',
        name_acronym: 'SIN',
        country: 'ITA',
        photo_url: null,
        tour: 'ATP',
        position: 1,
      },
    ])
  })

  it('shows matching players after debounce and navigates on select', async () => {
    const user = userEvent.setup()
    renderSearch()

    const input = screen.getByRole('combobox', { name: 'Search players' })
    await user.type(input, 'Sinn')

    await waitFor(() => {
      expect(api.searchPlayers).toHaveBeenCalledWith('Sinn')
    })

    expect(await screen.findByRole('option', { name: /Jannik Sinner/i })).toBeInTheDocument()

    await user.click(screen.getByRole('option', { name: /Jannik Sinner/i }))
    expect(await screen.findByText('Player profile')).toBeInTheDocument()
  })

  it('shows an empty state when nothing matches', async () => {
    vi.mocked(api.searchPlayers).mockResolvedValue([])
    const user = userEvent.setup()
    renderSearch()

    await user.type(screen.getByRole('combobox', { name: 'Search players' }), 'xyz')

    expect(await screen.findByText(/No players match/i)).toBeInTheDocument()
  })
})
