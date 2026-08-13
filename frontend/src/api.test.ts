import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  __setApiBaseUrlForTests,
  clearApiCache,
  fetchAtpRankings,
  fetchFinalMatch,
  fetchHealth,
  fetchPlayerSeason,
  fetchWtaRankings,
  isAbortError,
  isRemoteApiEnabled,
  searchDirectory,
} from './api'

afterEach(() => {
  __setApiBaseUrlForTests(undefined)
  clearApiCache()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('local snapshot data access', () => {
  it('uses snapshot mode when VITE_API_BASE_URL is unset', () => {
    __setApiBaseUrlForTests(null)
    expect(isRemoteApiEnabled()).toBe(false)
  })

  it('returns ATP rankings from the hardcoded snapshot', async () => {
    __setApiBaseUrlForTests(null)
    const response = await fetchAtpRankings()
    expect(response.standings.length).toBeGreaterThan(0)
    expect(response.standings[0]?.full_name).toBe('Jannik Sinner')
  })

  it('returns WTA rankings from the hardcoded snapshot', async () => {
    __setApiBaseUrlForTests(null)
    const response = await fetchWtaRankings()
    expect(response.standings[0]?.full_name).toBe('Aryna Sabalenka')
  })

  it('returns final match details from the hardcoded snapshot', async () => {
    __setApiBaseUrlForTests(null)
    const response = await fetchFinalMatch()
    expect(response.match.winner.full_name).toBe('Jannik Sinner')
    expect(response.match.runner_up.full_name).toBe('Alexander Zverev')
  })

  it('returns a full season profile when one exists', async () => {
    __setApiBaseUrlForTests(null)
    const response = await fetchPlayerSeason(1)
    expect(response.player.full_name).toBe('Jannik Sinner')
    expect(response.trajectory.length).toBeGreaterThan(0)
  })

  it('falls back to a minimal ATP profile when season data is missing', async () => {
    __setApiBaseUrlForTests(null)
    const response = await fetchPlayerSeason(5)
    expect(response.player.full_name).toBe('Alex de Minaur')
    expect(response.trajectory).toEqual([])
    expect(response.summary.titles).toBe(0)
  })

  it('throws when the player is unknown', async () => {
    __setApiBaseUrlForTests(null)
    await expect(fetchPlayerSeason(99999)).rejects.toThrow('Player not found')
  })

  it('searches players and pages from the snapshot directory', async () => {
    __setApiBaseUrlForTests(null)
    const sinnerHits = await searchDirectory('sinner')
    expect(sinnerHits[0]).toMatchObject({
      kind: 'player',
      label: 'Jannik Sinner',
      href: '/players/1',
    })

    const pageHits = await searchDirectory('wta')
    expect(pageHits.some((hit) => hit.href === '/wta')).toBe(true)
    expect(pageHits.every((hit) => hit.kind === 'page' || hit.detail.startsWith('WTA'))).toBe(true)
  })

  it('returns no directory hits for an empty query', async () => {
    __setApiBaseUrlForTests(null)
    await expect(searchDirectory('   ')).resolves.toEqual([])
  })

  it('honors AbortSignal for player season requests', async () => {
    __setApiBaseUrlForTests(null)
    const controller = new AbortController()
    controller.abort()
    await expect(fetchPlayerSeason(1, { signal: controller.signal })).rejects.toSatisfy(
      isAbortError,
    )
  })
})

describe('remote FastAPI data access', () => {
  it('fetches rankings from VITE_API_BASE_URL', async () => {
    __setApiBaseUrlForTests('https://api.example.com')
    expect(isRemoteApiEnabled()).toBe(true)

    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        context: { year: 2026, tournament_id: 2053 },
        standings: [{ position: 1, player_id: 1900, full_name: 'Live Player', points: 1 }],
      }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const response = await fetchAtpRankings()
    expect(fetchMock).toHaveBeenCalledWith(
      'https://api.example.com/api/rankings/atp',
      expect.objectContaining({ method: 'GET' }),
    )
    expect(response.standings[0]?.full_name).toBe('Live Player')
  })

  it('caches identical remote GETs', async () => {
    __setApiBaseUrlForTests('https://api.example.com/')
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ status: 'ok' }),
    })
    vi.stubGlobal('fetch', fetchMock)

    await fetchHealth()
    await fetchHealth()
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('maps remote 404 to Player not found', async () => {
    __setApiBaseUrlForTests('https://api.example.com')
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 404,
        json: async () => ({ detail: 'Player not found' }),
      }),
    )

    await expect(fetchPlayerSeason(99999)).rejects.toThrow('Player not found')
  })

  it('calls player season and final match routes', async () => {
    __setApiBaseUrlForTests('https://api.example.com')
    const fetchMock = vi.fn().mockImplementation(async (url: string) => {
      if (url.endsWith('/api/players/1900/season')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            context: { year: 2026, tournament_id: 2053 },
            player: { player_id: 1900, full_name: 'Jannik Sinner' },
            summary: {
              titles: 1,
              grand_slams: 1,
              best_result: 'Champion',
              best_result_tournament: 'Wimbledon',
              matches_won: 7,
              matches_lost: 0,
              win_pct: 100,
            },
            trajectory: [],
          }),
        }
      }
      if (url.endsWith('/api/match/final')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            context: { year: 2026, tournament_id: 2053 },
            match: {
              tournament: 'Wimbledon 2026',
              surface: 'Grass',
              date: '2026-07-12',
              venue: 'Centre Court',
              duration_minutes: 200,
              winner: { player_id: 1900, full_name: 'Jannik Sinner', seed: 1 },
              runner_up: { player_id: 1901, full_name: 'Alexander Zverev', seed: 2 },
              score: '6-4',
              sets: [],
              stats: {
                winner: {
                  aces: 1,
                  double_faults: 0,
                  winners: 1,
                  unforced_errors: 0,
                  first_serve_pct: 60,
                  break_points_saved: '1/1',
                },
                runner_up: {
                  aces: 0,
                  double_faults: 0,
                  winners: 0,
                  unforced_errors: 0,
                  first_serve_pct: 50,
                  break_points_saved: '0/1',
                },
              },
              highlights: [],
            },
          }),
        }
      }
      throw new Error(`unexpected url ${url}`)
    })
    vi.stubGlobal('fetch', fetchMock)

    const season = await fetchPlayerSeason(1900)
    const final = await fetchFinalMatch()
    expect(season.player.full_name).toBe('Jannik Sinner')
    expect(final.match.winner.full_name).toBe('Jannik Sinner')
  })
})
