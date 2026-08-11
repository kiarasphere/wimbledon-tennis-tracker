import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { searchPlayers, type PlayerSearchResult } from '../api'

const DEBOUNCE_MS = 300
const MAX_RESULTS = 8

export function PlayerSearch() {
  const navigate = useNavigate()
  const listboxId = useId()
  const inputId = useId()
  const containerRef = useRef<HTMLDivElement>(null)
  const [inputValue, setInputValue] = useState('')
  const [debouncedQuery, setDebouncedQuery] = useState('')
  const [results, setResults] = useState<PlayerSearchResult[]>([])
  const [open, setOpen] = useState(false)
  const [activeIndex, setActiveIndex] = useState(-1)

  useEffect(() => {
    const handle = window.setTimeout(() => {
      setDebouncedQuery(inputValue.trim())
    }, DEBOUNCE_MS)
    return () => window.clearTimeout(handle)
  }, [inputValue])

  useEffect(() => {
    let cancelled = false

    void searchPlayers(debouncedQuery).then((matches) => {
      if (cancelled) return
      const next = matches.slice(0, MAX_RESULTS)
      setResults(next)
      setActiveIndex(next.length > 0 ? 0 : -1)
      setOpen(debouncedQuery.length > 0)
    })

    return () => {
      cancelled = true
    }
  }, [debouncedQuery])

  useEffect(() => {
    function handlePointerDown(event: MouseEvent) {
      if (!containerRef.current?.contains(event.target as Node)) {
        setOpen(false)
      }
    }

    document.addEventListener('mousedown', handlePointerDown)
    return () => document.removeEventListener('mousedown', handlePointerDown)
  }, [])

  function selectPlayer(player: PlayerSearchResult) {
    setInputValue('')
    setDebouncedQuery('')
    setResults([])
    setOpen(false)
    setActiveIndex(-1)
    navigate(`/players/${player.player_id}`)
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (!open || results.length === 0) {
      if (event.key === 'Escape') {
        setOpen(false)
      }
      return
    }

    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setActiveIndex((index) => (index + 1) % results.length)
      return
    }

    if (event.key === 'ArrowUp') {
      event.preventDefault()
      setActiveIndex((index) => (index <= 0 ? results.length - 1 : index - 1))
      return
    }

    if (event.key === 'Enter' && activeIndex >= 0) {
      event.preventDefault()
      const player = results[activeIndex]
      if (player) selectPlayer(player)
      return
    }

    if (event.key === 'Escape') {
      event.preventDefault()
      setOpen(false)
    }
  }

  const showResults = open && debouncedQuery.length > 0

  return (
    <div className="player-search" ref={containerRef}>
      <label className="visually-hidden" htmlFor={inputId}>
        Search players
      </label>
      <div className="player-search-field">
        <span className="player-search-icon" aria-hidden="true">
          ⌕
        </span>
        <input
          id={inputId}
          type="search"
          role="combobox"
          className="player-search-input"
          placeholder="Search players…"
          value={inputValue}
          autoComplete="off"
          aria-autocomplete="list"
          aria-expanded={showResults}
          aria-controls={listboxId}
          aria-activedescendant={
            activeIndex >= 0 ? `${listboxId}-option-${activeIndex}` : undefined
          }
          onChange={(event) => {
            setInputValue(event.target.value)
            setOpen(true)
          }}
          onFocus={() => {
            if (debouncedQuery.length > 0) setOpen(true)
          }}
          onKeyDown={handleKeyDown}
        />
      </div>
      {showResults ? (
        <ul id={listboxId} className="player-search-results" role="listbox">
          {results.length === 0 ? (
            <li className="player-search-empty" role="option" aria-selected="false">
              No players match “{debouncedQuery}”
            </li>
          ) : (
            results.map((player, index) => (
              <li key={`${player.tour}-${player.player_id}`} role="presentation">
                <button
                  type="button"
                  id={`${listboxId}-option-${index}`}
                  role="option"
                  aria-selected={index === activeIndex}
                  className={
                    index === activeIndex
                      ? 'player-search-option active'
                      : 'player-search-option'
                  }
                  onMouseEnter={() => setActiveIndex(index)}
                  onClick={() => selectPlayer(player)}
                >
                  <span className="player-search-option-main">
                    <span className="player-search-name">
                      {player.full_name ?? `Player ${player.player_id}`}
                    </span>
                    <span className="player-search-meta">
                      {player.tour} · #{player.position}
                      {player.country ? ` · ${player.country}` : ''}
                    </span>
                  </span>
                </button>
              </li>
            ))
          )}
        </ul>
      ) : null}
    </div>
  )
}
