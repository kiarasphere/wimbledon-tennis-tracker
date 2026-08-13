/**
 * Tennis Tracker data access.
 *
 * - Default (no VITE_API_BASE_URL): read local `snapshot.json` — no network.
 * - When VITE_API_BASE_URL is set: fetch from FastAPI routes (live path for Vercel).
 *
 * All HTTP goes through this module (single gateway). Remote responses are
 * cached in memory to avoid duplicate requests across navigations.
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

export interface HealthResponse {
  status: string
}

export type SearchHitKind = 'player' | 'page'

export interface SearchHit {
  kind: SearchHitKind
  id: string
  label: string
  detail: string
  href: string
}

export interface FetchOptions {
  signal?: AbortSignal
  timeoutMs?: number
}

const SEARCH_RESULT_LIMIT = 8

const SEARCHABLE_PAGES: SearchHit[] = [
  { kind: 'page', id: 'page-atp', label: 'ATP Rankings', detail: 'Page', href: '/atp' },
  { kind: 'page', id: 'page-wta', label: 'WTA Rankings', detail: 'Page', href: '/wta' },
  {
    kind: 'page',
    id: 'page-countries',
    label: 'Country Rankings',
    detail: 'Page',
    href: '/countries',
  },
  {
    kind: 'page',
    id: 'page-results',
    label: 'Wimbledon Results',
    detail: 'Page',
    href: '/results',
  },
  { kind: 'page', id: 'page-final', label: 'Wimbledon Final', detail: 'Page', href: '/final' },
]

const DEFAULT_TIMEOUT_MS = 15_000
const CACHE_TTL_MS = 60_000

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

type CacheEntry = { expiresAt: number; value: unknown }

const responseCache = new Map<string, CacheEntry>()
/** Test-only override; null means "use import.meta.env". */
let apiBaseUrlOverride: string | null | undefined

function normalizeBaseUrl(raw: string | undefined): string {
  return (raw ?? '').trim().replace(/\/+$/, '')
}

/** Resolved API origin, or empty string for local snapshot mode. */
export function getApiBaseUrl(): string {
  if (apiBaseUrlOverride !== undefined) {
    return normalizeBaseUrl(apiBaseUrlOverride ?? '')
  }
  return normalizeBaseUrl(import.meta.env.VITE_API_BASE_URL)
}

export function isRemoteApiEnabled(): boolean {
  return getApiBaseUrl().length > 0
}

/** @internal vitest helper — pass null to force snapshot mode, undefined to clear. */
export function __setApiBaseUrlForTests(url: string | null | undefined): void {
  apiBaseUrlOverride = url
  clearApiCache()
}

export function clearApiCache(): void {
  responseCache.clear()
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

async function apiGet<T>(path: string, options?: FetchOptions): Promise<T> {
  assertNotAborted(options)

  const base = getApiBaseUrl()
  const url = `${base}${path.startsWith('/') ? path : `/${path}`}`
  const cached = responseCache.get(url)
  const now = Date.now()
  if (cached && cached.expiresAt > now) {
    return cached.value as T
  }

  const timeoutMs = options?.timeoutMs ?? DEFAULT_TIMEOUT_MS
  const controller = new AbortController()
  const onAbort = () => controller.abort()
  options?.signal?.addEventListener('abort', onAbort)
  const timer = window.setTimeout(() => controller.abort(), timeoutMs)

  try {
    const response = await fetch(url, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal: controller.signal,
    })

    if (response.status === 404) {
      const body = (await response.json().catch(() => null)) as { detail?: string } | null
      throw new Error(body?.detail || 'Player not found')
    }

    if (!response.ok) {
      throw new Error(`API ${path} failed (${response.status})`)
    }

    const payload = (await response.json()) as T
    responseCache.set(url, { expiresAt: now + CACHE_TTL_MS, value: payload })
    return payload
  } catch (err) {
    if (isAbortError(err)) {
      throw err instanceof DOMException ? err : new DOMException('Aborted', 'AbortError')
    }
    throw err
  } finally {
    window.clearTimeout(timer)
    options?.signal?.removeEventListener('abort', onAbort)
  }
}

export function fetchHealth(options?: FetchOptions): Promise<HealthResponse> {
  if (!isRemoteApiEnabled()) {
    return resolveLocal({ status: 'ok' }, options)
  }
  return apiGet<HealthResponse>('/api/health', options)
}

export function fetchAtpRankings(options?: FetchOptions): Promise<PlayerRankingsResponse> {
  if (!isRemoteApiEnabled()) {
    return resolveLocal(data.atpRankings, options)
  }
  return apiGet<PlayerRankingsResponse>('/api/rankings/atp', options)
}

export function fetchWtaRankings(options?: FetchOptions): Promise<PlayerRankingsResponse> {
  if (!isRemoteApiEnabled()) {
    return resolveLocal(data.wtaRankings, options)
  }
  return apiGet<PlayerRankingsResponse>('/api/rankings/wta', options)
}

export function fetchCountryRankings(options?: FetchOptions): Promise<CountryRankingsResponse> {
  if (!isRemoteApiEnabled()) {
    return resolveLocal(data.countryRankings, options)
  }
  return apiGet<CountryRankingsResponse>('/api/rankings/countries', options)
}

export function fetchLatestResults(options?: FetchOptions): Promise<TournamentResultsResponse> {
  if (!isRemoteApiEnabled()) {
    return resolveLocal(data.latestResults, options)
  }
  return apiGet<TournamentResultsResponse>('/api/results/latest', options)
}

export function fetchFinalMatch(options?: FetchOptions): Promise<FinalMatchResponse> {
  if (!isRemoteApiEnabled()) {
    return resolveLocal(data.finalMatch, options)
  }
  return apiGet<FinalMatchResponse>('/api/match/final', options)
}

function playerSearchHaystack(standing: PlayerStanding): string {
  return [standing.full_name, standing.name_acronym, standing.country]
    .filter((value): value is string => Boolean(value))
    .join(' ')
    .toLowerCase()
}

function toPlayerHit(standing: PlayerStanding, tour: 'ATP' | 'WTA'): SearchHit {
  return {
    kind: 'player',
    id: `${tour.toLowerCase()}-${standing.player_id}`,
    label: standing.full_name ?? standing.name_acronym ?? `Player ${standing.player_id}`,
    detail: `${tour} #${standing.position}${standing.country ? ` · ${standing.country}` : ''}`,
    href: `/players/${standing.player_id}`,
  }
}

/** Client-side directory search over cached ATP/WTA rankings plus primary pages. */
export async function searchDirectory(
  query: string,
  options?: FetchOptions,
): Promise<SearchHit[]> {
  const needle = query.trim().toLowerCase()
  if (!needle) {
    return []
  }

  const [atp, wta] = await Promise.all([fetchAtpRankings(options), fetchWtaRankings(options)])

  const pageHits = SEARCHABLE_PAGES.filter(
    (page) => page.label.toLowerCase().includes(needle) || page.detail.toLowerCase().includes(needle),
  )
  const playerHits = [
    ...atp.standings
      .filter((standing) => playerSearchHaystack(standing).includes(needle))
      .map((standing) => toPlayerHit(standing, 'ATP')),
    ...wta.standings
      .filter((standing) => playerSearchHaystack(standing).includes(needle))
      .map((standing) => toPlayerHit(standing, 'WTA')),
  ]

  return [...pageHits, ...playerHits].slice(0, SEARCH_RESULT_LIMIT)
}

export async function fetchPlayerSeason(
  playerId: number,
  options?: FetchOptions,
): Promise<PlayerSeasonResponse> {
  if (isRemoteApiEnabled()) {
    return apiGet<PlayerSeasonResponse>(`/api/players/${playerId}/season`, options)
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
