/**
 * Tennis Tracker data access.
 *
 * Local/dev default: HTTP-fetch the FastAPI BFF (`VITE_API_BASE_URL`, default
 * http://localhost:8000). Production static deploys (Vercel) use the bundled
 * snapshot unless `VITE_API_BASE_URL` is set. Force snapshot with
 * `VITE_USE_SNAPSHOT=true`.
 */

import snapshot from './data/snapshot.json' with { type: 'json' }

export interface SeasonContext {
  year: number
  tournament_id: number
  tournament_name: string | null
  tournament_official_name: string | null
  country_name: string | null
  location: string | null
  surface: string | null
  event_name: string | null
  date_start: string | null
}

export interface PlayerStanding {
  position: number
  position_start: number
  player_id: number
  full_name: string | null
  name_acronym: string | null
  country: string | null
  country_colour: string | null
  photo_url: string | null
  points: number
  points_start: number
}

export interface PlayerRankingsResponse {
  context: SeasonContext
  standings: PlayerStanding[]
}

export interface CountryStanding {
  position: number
  position_start: number
  country: string
  country_colour: string | null
  points: number
  points_start: number
  player_count: number
}

export interface CountryRankingsResponse {
  context: SeasonContext
  standings: CountryStanding[]
}

export interface TournamentResult {
  position: number
  seed: number | null
  player_id: number
  full_name: string | null
  name_acronym: string | null
  country: string | null
  country_colour: string | null
  photo_url: string | null
  round_reached: string | null
  score: string | null
  retired: boolean
  walkover: boolean
}

export interface TournamentResultsResponse {
  context: SeasonContext
  results: TournamentResult[]
}

export interface PlayerProfile {
  player_id: number
  full_name: string | null
  name_acronym: string | null
  country: string | null
  country_colour: string | null
  photo_url: string | null
}

export interface PlayerSeasonSummary {
  titles: number
  grand_slams: number
  best_result: string | null
  best_result_tournament: string | null
  matches_won: number
  matches_lost: number
  win_pct: number
}

export interface PlayerSeasonRound {
  round: number
  tournament_id: number
  tournament_name: string | null
  date_start: string | null
  surface: string | null
  ranking_points: number | null
  ranking_position: number | null
  seed: number | null
  result: string | null
  opponent: string | null
}

export interface PlayerSeasonResponse {
  context: SeasonContext
  player: PlayerProfile
  summary: PlayerSeasonSummary
  trajectory: PlayerSeasonRound[]
}

export interface MatchPlayer {
  player_id: number
  full_name: string | null
  name_acronym: string | null
  country: string | null
  country_colour: string | null
  seed: number | null
}

export interface MatchSet {
  set: number
  winner_games: number
  runner_up_games: number
  tiebreak: boolean
  winner_tb: number | null
  runner_up_tb: number | null
}

export interface MatchPlayerStats {
  aces: number
  double_faults: number
  winners: number
  unforced_errors: number
  first_serve_pct: number
  break_points_saved: string
}

export interface MatchHighlight {
  time: string
  description: string
}

export interface FinalMatch {
  tournament: string
  surface: string
  date: string
  venue: string
  duration_minutes: number
  winner: MatchPlayer
  runner_up: MatchPlayer
  score: string
  sets: MatchSet[]
  stats: {
    winner: MatchPlayerStats
    runner_up: MatchPlayerStats
  }
  highlights: MatchHighlight[]
}

export interface FinalMatchResponse {
  context: SeasonContext
  match: FinalMatch
}

export interface FetchOptions {
  signal?: AbortSignal
  timeoutMs?: number
}

const DEFAULT_API_BASE = 'http://localhost:8000'
const DEFAULT_TIMEOUT_MS = 15000

const data = snapshot as {
  atpRankings: PlayerRankingsResponse
  wtaRankings: PlayerRankingsResponse
  countryRankings: CountryRankingsResponse
  latestResults: TournamentResultsResponse
  finalMatch: FinalMatchResponse
  playerSeasons: Record<string, PlayerSeasonResponse>
  atpPlayerProfiles: Record<string, PlayerProfile>
  context: SeasonContext
}

export function shouldUseSnapshot(): boolean {
  if (import.meta.env.VITE_USE_SNAPSHOT === 'true') return true
  if (import.meta.env.VITE_USE_SNAPSHOT === 'false') return false
  // Static production deploy without a configured BFF → bundled snapshot
  if (import.meta.env.PROD && !import.meta.env.VITE_API_BASE_URL) return true
  return false
}

export function apiBaseUrl(): string {
  const raw = import.meta.env.VITE_API_BASE_URL
  if (typeof raw === 'string' && raw.trim()) {
    return raw.replace(/\/$/, '')
  }
  return DEFAULT_API_BASE
}

function isAbortError(err: unknown): boolean {
  return err instanceof DOMException
    ? err.name === 'AbortError'
    : err instanceof Error && err.name === 'AbortError'
}

function assertNotAborted(options?: FetchOptions): void {
  if (options?.signal?.aborted) {
    throw new DOMException('Aborted', 'AbortError')
  }
}

async function resolveLocal<T>(value: T, options?: FetchOptions): Promise<T> {
  assertNotAborted(options)
  return value
}

async function fetchJson<T>(path: string, options?: FetchOptions): Promise<T> {
  assertNotAborted(options)

  const timeoutMs = options?.timeoutMs ?? DEFAULT_TIMEOUT_MS
  const controller = new AbortController()
  const onAbort = () => controller.abort()
  options?.signal?.addEventListener('abort', onAbort)

  const timer = setTimeout(() => controller.abort(), timeoutMs)
  try {
    const response = await fetch(`${apiBaseUrl()}${path}`, {
      signal: controller.signal,
      headers: { Accept: 'application/json' },
    })
    if (!response.ok) {
      let detail = `Request failed (${response.status})`
      try {
        const body = (await response.json()) as { detail?: string }
        if (typeof body.detail === 'string' && body.detail) {
          detail = body.detail
        }
      } catch {
        // ignore body parse errors
      }
      throw new Error(detail)
    }
    return (await response.json()) as T
  } catch (err) {
    if (isAbortError(err)) {
      throw err
    }
    throw err instanceof Error ? err : new Error('Request failed')
  } finally {
    clearTimeout(timer)
    options?.signal?.removeEventListener('abort', onAbort)
  }
}

export function fetchAtpRankings(options?: FetchOptions): Promise<PlayerRankingsResponse> {
  if (shouldUseSnapshot()) {
    return resolveLocal(data.atpRankings, options)
  }
  return fetchJson('/api/rankings/atp', options)
}

export function fetchWtaRankings(options?: FetchOptions): Promise<PlayerRankingsResponse> {
  if (shouldUseSnapshot()) {
    return resolveLocal(data.wtaRankings, options)
  }
  return fetchJson('/api/rankings/wta', options)
}

export function fetchCountryRankings(options?: FetchOptions): Promise<CountryRankingsResponse> {
  if (shouldUseSnapshot()) {
    return resolveLocal(data.countryRankings, options)
  }
  return fetchJson('/api/rankings/countries', options)
}

export function fetchLatestResults(options?: FetchOptions): Promise<TournamentResultsResponse> {
  if (shouldUseSnapshot()) {
    return resolveLocal(data.latestResults, options)
  }
  return fetchJson('/api/results/latest', options)
}

export function fetchFinalMatch(options?: FetchOptions): Promise<FinalMatchResponse> {
  if (shouldUseSnapshot()) {
    return resolveLocal(data.finalMatch, options)
  }
  return fetchJson('/api/match/final', options)
}

export async function fetchPlayerSeason(
  playerId: number,
  options?: FetchOptions,
): Promise<PlayerSeasonResponse> {
  if (!shouldUseSnapshot()) {
    return fetchJson(`/api/players/${playerId}/season`, options)
  }

  assertNotAborted(options)

  const season = data.playerSeasons[String(playerId)]
  if (season) {
    return season
  }

  const profile = data.atpPlayerProfiles[String(playerId)]
  if (profile) {
    return {
      context: data.context,
      player: profile,
      summary: {
        titles: 0,
        grand_slams: 0,
        best_result: null,
        best_result_tournament: null,
        matches_won: 0,
        matches_lost: 0,
        win_pct: 0,
      },
      trajectory: [],
    }
  }

  throw new Error('Player not found')
}

export { isAbortError }
