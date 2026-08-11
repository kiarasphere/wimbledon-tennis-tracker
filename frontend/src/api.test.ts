import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  apiBaseUrl,
  fetchAtpRankings,
  fetchFinalMatch,
  fetchPlayerSeason,
  fetchWtaRankings,
  isAbortError,
  shouldUseSnapshot,
} from './api'

describe('api client mode', () => {
  afterEach(() => {
    vi.unstubAllEnvs()
    vi.unstubAllGlobals()
  })

  it('uses snapshot when VITE_USE_SNAPSHOT=true', () => {
    vi.stubEnv('VITE_USE_SNAPSHOT', 'true')
    expect(shouldUseSnapshot()).toBe(true)
  })

  it('defaults to live HTTP in non-production without snapshot flag', () => {
    vi.stubEnv('VITE_USE_SNAPSHOT', '')
    vi.stubEnv('PROD', false)
    vi.stubEnv('VITE_API_BASE_URL', '')
    expect(shouldUseSnapshot()).toBe(false)
    expect(apiBaseUrl()).toBe('http://localhost:8000')
  })
})

describe('HTTP data access', () => {
  beforeEach(() => {
    vi.stubEnv('VITE_USE_SNAPSHOT', 'false')
    vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  })

  afterEach(() => {
    vi.unstubAllEnvs()
    vi.unstubAllGlobals()
  })

  it('fetches ATP rankings from the backend', async () => {
    const payload = {
      context: {
        year: 2026,
        tournament_id: 1,
        tournament_name: 'ATP Rankings',
        tournament_official_name: null,
        country_name: null,
        location: null,
        surface: null,
        event_name: 'ATP Live Rankings',
        date_start: '2026-08-11',
      },
      standings: [
        {
          position: 1,
          position_start: 1,
          player_id: 2072,
          full_name: 'Live Player',
          name_acronym: 'LIV',
          country: 'ITA',
          country_colour: '009246',
          photo_url: null,
          points: 1000,
          points_start: 1000,
        },
      ],
    }
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => payload,
      }),
    )

    const response = await fetchAtpRankings()
    expect(response.standings[0]?.full_name).toBe('Live Player')
    expect(fetch).toHaveBeenCalledWith(
      'http://localhost:8000/api/rankings/atp',
      expect.objectContaining({ headers: { Accept: 'application/json' } }),
    )
  })

  it('fetches WTA rankings from the backend', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          context: {
            year: 2026,
            tournament_id: 1,
            tournament_name: 'WTA',
            tournament_official_name: null,
            country_name: null,
            location: null,
            surface: null,
            event_name: null,
            date_start: null,
          },
          standings: [
            {
              position: 1,
              position_start: 1,
              player_id: 1,
              full_name: 'WTA Live',
              name_acronym: 'WTA',
              country: 'USA',
              country_colour: null,
              photo_url: null,
              points: 1,
              points_start: 1,
            },
          ],
        }),
      }),
    )
    const response = await fetchWtaRankings()
    expect(response.standings[0]?.full_name).toBe('WTA Live')
  })

  it('fetches final match from the backend', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          context: {
            year: 2026,
            tournament_id: 1,
            tournament_name: 'Event',
            tournament_official_name: null,
            country_name: null,
            location: null,
            surface: 'Hard',
            event_name: null,
            date_start: '2026-08-10',
          },
          match: {
            tournament: 'Event',
            surface: 'Hard',
            date: '2026-08-10',
            venue: 'Court',
            duration_minutes: 0,
            winner: {
              player_id: 1,
              full_name: 'Winner',
              name_acronym: 'WIN',
              country: null,
              country_colour: null,
              seed: null,
            },
            runner_up: {
              player_id: 2,
              full_name: 'Runner',
              name_acronym: 'RUN',
              country: null,
              country_colour: null,
              seed: null,
            },
            score: '6-3, 6-2',
            sets: [],
            stats: {
              winner: {
                aces: 0,
                double_faults: 0,
                winners: 0,
                unforced_errors: 0,
                first_serve_pct: 0,
                break_points_saved: '0/0',
              },
              runner_up: {
                aces: 0,
                double_faults: 0,
                winners: 0,
                unforced_errors: 0,
                first_serve_pct: 0,
                break_points_saved: '0/0',
              },
            },
            highlights: [],
          },
        }),
      }),
    )
    const response = await fetchFinalMatch()
    expect(response.match.winner.full_name).toBe('Winner')
  })

  it('surfaces backend 404 detail for unknown players', async () => {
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

  it('honors AbortSignal for player season requests', async () => {
    const controller = new AbortController()
    controller.abort()
    await expect(fetchPlayerSeason(1, { signal: controller.signal })).rejects.toSatisfy(
      isAbortError,
    )
  })
})

describe('snapshot data access', () => {
  beforeEach(() => {
    vi.stubEnv('VITE_USE_SNAPSHOT', 'true')
  })

  afterEach(() => {
    vi.unstubAllEnvs()
  })

  it('returns ATP rankings from the hardcoded snapshot', async () => {
    const response = await fetchAtpRankings()
    expect(response.standings.length).toBeGreaterThan(0)
    expect(response.standings[0]?.full_name).toBe('Jannik Sinner')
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
})
