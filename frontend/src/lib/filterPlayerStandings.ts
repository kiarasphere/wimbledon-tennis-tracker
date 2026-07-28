import type { PlayerStanding } from '../api'

/** Case-insensitive match on player name, acronym, or country code. */
export function filterPlayerStandings(
  standings: PlayerStanding[],
  query: string,
): PlayerStanding[] {
  const normalized = query.trim().toLowerCase()
  if (!normalized) {
    return standings
  }

  return standings.filter((row) => {
    const haystack = [row.full_name, row.name_acronym, row.country]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
    return haystack.includes(normalized)
  })
}
