import { describe, expect, it } from 'vitest'
import {
  fetchAtpRankings,
  fetchFinalMatch,
  fetchPlayerSeason,
  fetchWtaRankings,
  isAbortError,
  searchPlayers,
} from './api'

describe('local snapshot data access', () => {
  it('returns ATP rankings from the hardcoded snapshot', async () => {
    const response = await fetchAtpRankings()
    expect(response.standings.length).toBeGreaterThan(0)
    expect(response.standings[0]?.full_name).toBe('Jannik Sinner')
  })

  it('returns WTA rankings from the hardcoded snapshot', async () => {
    const response = await fetchWtaRankings()
    expect(response.standings[0]?.full_name).toBe('Aryna Sabalenka')
  })

  it('returns final match details from the hardcoded snapshot', async () => {
    const response = await fetchFinalMatch()
    expect(response.match.winner.full_name).toBe('Jannik Sinner')
    expect(response.match.runner_up.full_name).toBe('Alexander Zverev')
  })

  it('returns a full season profile when one exists', async () => {
    const response = await fetchPlayerSeason(1)
    expect(response.player.full_name).toBe('Jannik Sinner')
    expect(response.trajectory.length).toBeGreaterThan(0)
  })

  it('falls back to a minimal ATP profile when season data is missing', async () => {
    const response = await fetchPlayerSeason(5)
    expect(response.player.full_name).toBe('Alex de Minaur')
    expect(response.trajectory).toEqual([])
    expect(response.summary.titles).toBe(0)
  })

  it('throws when the player is unknown', async () => {
    await expect(fetchPlayerSeason(99999)).rejects.toThrow('Player not found')
  })

  it('honors AbortSignal for player season requests', async () => {
    const controller = new AbortController()
    controller.abort()
    await expect(fetchPlayerSeason(1, { signal: controller.signal })).rejects.toSatisfy(
      isAbortError,
    )
  })

  it('searches ATP players that have resolvable profiles', async () => {
    const results = await searchPlayers('sinn')
    expect(results.some((player) => player.full_name === 'Jannik Sinner')).toBe(true)
    expect(results.every((player) => player.tour === 'ATP')).toBe(true)
  })

  it('omits WTA players that have no profile data', async () => {
    const results = await searchPlayers('sab')
    expect(results.some((player) => player.full_name === 'Aryna Sabalenka')).toBe(false)
  })

  it('returns an empty list for blank search queries', async () => {
    await expect(searchPlayers('   ')).resolves.toEqual([])
  })
})
