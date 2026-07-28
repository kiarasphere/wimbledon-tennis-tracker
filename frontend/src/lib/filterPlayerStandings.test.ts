import { describe, expect, it } from 'vitest'
import { filterPlayerStandings } from './filterPlayerStandings'
import { mockAtpRankings } from '../test/fixtures'

describe('filterPlayerStandings', () => {
  const standings = mockAtpRankings.standings

  it('returns all rows for empty or whitespace query', () => {
    expect(filterPlayerStandings(standings, '')).toEqual(standings)
    expect(filterPlayerStandings(standings, '   ')).toEqual(standings)
  })

  it('filters by full name (case-insensitive)', () => {
    const result = filterPlayerStandings(standings, 'sinner')
    expect(result).toHaveLength(1)
    expect(result[0]?.full_name).toBe('Jannik Sinner')
  })

  it('filters by acronym', () => {
    const result = filterPlayerStandings(standings, 'zve')
    expect(result).toHaveLength(1)
    expect(result[0]?.name_acronym).toBe('ZVE')
  })

  it('filters by country code', () => {
    const result = filterPlayerStandings(standings, 'ita')
    expect(result).toHaveLength(1)
    expect(result[0]?.country).toBe('ITA')
  })

  it('returns empty array when nothing matches', () => {
    expect(filterPlayerStandings(standings, 'nadal')).toEqual([])
  })
})
