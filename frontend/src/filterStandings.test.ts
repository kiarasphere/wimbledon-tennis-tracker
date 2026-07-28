import { describe, expect, it } from 'vitest'
import { filterPlayerStandings } from './filterStandings'
import { mockAtpRankings } from './test/fixtures'

describe('filterPlayerStandings', () => {
  const standings = mockAtpRankings.standings

  it('returns all rows when query is empty or whitespace', () => {
    expect(filterPlayerStandings(standings, '')).toEqual(standings)
    expect(filterPlayerStandings(standings, '   ')).toEqual(standings)
  })

  it('matches full name case-insensitively', () => {
    expect(filterPlayerStandings(standings, 'sinner')).toEqual([standings[0]])
  })

  it('matches name acronym', () => {
    expect(filterPlayerStandings(standings, 'zve')).toEqual([standings[1]])
  })

  it('matches country code', () => {
    expect(filterPlayerStandings(standings, 'ita')).toEqual([standings[0]])
  })

  it('returns empty array when nothing matches', () => {
    expect(filterPlayerStandings(standings, 'nadal')).toEqual([])
  })
})
