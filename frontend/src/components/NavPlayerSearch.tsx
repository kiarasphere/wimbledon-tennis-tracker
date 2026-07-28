import { useEffect, useId, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { getPlayerSearchIndex, type PlayerSearchEntry } from '../api'
import { filterPlayersByName } from '../lib/filterPlayersByName'

const DEBOUNCE_MS = 300
const MAX_RESULTS = 8

export function NavPlayerSearch() {
  const navigate = useNavigate()
  const inputId = useId()
  const listId = useId()
  const rootRef = useRef<HTMLDivElement>(null)
  const [players] = useState<PlayerSearchEntry[]>(() => getPlayerSearchIndex())

  const [query, setQuery] = useState('')
  const [debouncedQuery, setDebouncedQuery] = useState('')
  const [open, setOpen] = useState(false)

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      setDebouncedQuery(query)
    }, DEBOUNCE_MS)
    return () => window.clearTimeout(timeoutId)
  }, [query])

  useEffect(() => {
    function handlePointerDown(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) {
        setOpen(false)
      }
    }

    document.addEventListener('mousedown', handlePointerDown)
    return () => document.removeEventListener('mousedown', handlePointerDown)
  }, [])

  const trimmedQuery = debouncedQuery.trim()
  const matches =
    trimmedQuery.length > 0 ? filterPlayersByName(players, debouncedQuery) : []
  const visibleMatches = matches.slice(0, MAX_RESULTS)
  const showPanel = open && trimmedQuery.length > 0

  function resetToIdle() {
    setQuery('')
    setDebouncedQuery('')
    setOpen(false)
  }

  function selectPlayer(player: PlayerSearchEntry) {
    navigate(`/players/${player.player_id}`)
    resetToIdle()
  }

  return (
    <div className="nav-player-search" ref={rootRef}>
      <label className="nav-player-search-label" htmlFor={inputId}>
        Search players
      </label>
      <div className="nav-player-search-field">
        <svg
          className="nav-player-search-icon"
          viewBox="0 0 20 20"
          width="16"
          height="16"
          aria-hidden="true"
          focusable="false"
        >
          <circle
            cx="8.5"
            cy="8.5"
            r="5.5"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.75"
          />
          <path
            d="M12.75 12.75 16.5 16.5"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.75"
            strokeLinecap="round"
          />
        </svg>
        <input
          id={inputId}
          type="search"
          className="nav-player-search-input"
          placeholder="Search players…"
          value={query}
          autoComplete="off"
          spellCheck={false}
          role="combobox"
          aria-expanded={showPanel}
          aria-controls={listId}
          aria-autocomplete="list"
          onFocus={() => setOpen(true)}
          onChange={(event) => {
            const next = event.target.value
            setQuery(next)
            // Empty query must close the panel immediately (no debounce wait).
            if (!next.trim()) {
              setDebouncedQuery('')
            }
            setOpen(true)
          }}
        />
        {query ? (
          <button
            type="button"
            className="nav-player-search-clear"
            onClick={resetToIdle}
            aria-label="Clear search"
          >
            Clear
          </button>
        ) : null}
      </div>

      {showPanel ? (
        <div className="nav-player-search-panel" id={listId} role="listbox">
          {visibleMatches.length === 0 ? (
            <p className="nav-player-search-status">No players match.</p>
          ) : (
            <ul className="nav-player-search-results">
              {visibleMatches.map((player) => {
                const label = player.full_name ?? player.name_acronym ?? `Player ${player.player_id}`
                return (
                  <li key={`${player.tour}-${player.player_id}`}>
                    <button
                      type="button"
                      className="nav-player-search-result"
                      role="option"
                      onMouseDown={(event) => event.preventDefault()}
                      onClick={() => selectPlayer(player)}
                    >
                      <span className="nav-player-search-result-name">{label}</span>
                      <span className="nav-player-search-result-meta">
                        {player.tour} #{player.position}
                        {player.country ? ` · ${player.country}` : ''}
                      </span>
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      ) : null}
    </div>
  )
}
