import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { isAbortError, searchDirectory } from '../api'
import type { SearchHit } from '../api'

const SEARCH_DEBOUNCE_MS = 400

export function NavSearch() {
  const navigate = useNavigate()
  const listboxId = useId()
  const rootRef = useRef<HTMLDivElement>(null)
  const [query, setQuery] = useState('')
  const [debouncedQuery, setDebouncedQuery] = useState('')
  const [hits, setHits] = useState<SearchHit[]>([])
  const [open, setOpen] = useState(false)
  const [activeIndex, setActiveIndex] = useState(0)

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(query.trim())
    }, SEARCH_DEBOUNCE_MS)
    return () => window.clearTimeout(timer)
  }, [query])

  useEffect(() => {
    if (!debouncedQuery) {
      setHits([])
      setOpen(false)
      return
    }

    const controller = new AbortController()
    searchDirectory(debouncedQuery, { signal: controller.signal })
      .then((results) => {
        setHits(results)
        setActiveIndex(0)
        setOpen(true)
      })
      .catch((error: unknown) => {
        if (!isAbortError(error)) {
          setHits([])
          setOpen(true)
        }
      })

    return () => controller.abort()
  }, [debouncedQuery])

  useEffect(() => {
    const onPointerDown = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener('pointerdown', onPointerDown)
    return () => document.removeEventListener('pointerdown', onPointerDown)
  }, [])

  const goToHit = (hit: SearchHit) => {
    navigate(hit.href)
    setQuery('')
    setDebouncedQuery('')
    setHits([])
    setOpen(false)
  }

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Escape') {
      setOpen(false)
      return
    }
    if (!open || hits.length === 0) {
      return
    }
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setActiveIndex((index) => (index + 1) % hits.length)
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      setActiveIndex((index) => (index - 1 + hits.length) % hits.length)
    } else if (event.key === 'Enter') {
      event.preventDefault()
      const hit = hits[activeIndex]
      if (hit) {
        goToHit(hit)
      }
    }
  }

  const showEmpty = open && debouncedQuery.length > 0 && hits.length === 0

  return (
    <div className="nav-search" ref={rootRef}>
      <label className="nav-search-label" htmlFor="top-nav-search">
        Search
      </label>
      <div className="nav-search-field">
        <svg className="nav-search-icon" viewBox="0 0 20 20" aria-hidden="true">
          <circle cx="8.5" cy="8.5" r="5.25" fill="none" stroke="currentColor" strokeWidth="1.75" />
          <path d="M12.4 12.4 17 17" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" />
        </svg>
        <input
          id="top-nav-search"
          type="search"
          className="nav-search-input"
          placeholder="Search players or pages"
          autoComplete="off"
          value={query}
          role="combobox"
          aria-expanded={open}
          aria-controls={listboxId}
          aria-autocomplete="list"
          aria-activedescendant={open && hits[activeIndex] ? `${listboxId}-${hits[activeIndex].id}` : undefined}
          onChange={(event) => setQuery(event.target.value)}
          onFocus={() => {
            if (hits.length > 0 || (debouncedQuery && hits.length === 0)) {
              setOpen(true)
            }
          }}
          onKeyDown={onKeyDown}
        />
      </div>
      {open && (hits.length > 0 || showEmpty) ? (
        <ul className="nav-search-results" id={listboxId} role="listbox">
          {showEmpty ? (
            <li className="nav-search-empty" role="status">
              No matches for “{debouncedQuery}”
            </li>
          ) : (
            hits.map((hit, index) => (
              <li key={hit.id} role="presentation">
                <button
                  type="button"
                  id={`${listboxId}-${hit.id}`}
                  role="option"
                  aria-selected={index === activeIndex}
                  className={index === activeIndex ? 'nav-search-option active' : 'nav-search-option'}
                  onMouseEnter={() => setActiveIndex(index)}
                  onClick={() => goToHit(hit)}
                >
                  <span className="nav-search-option-label">{hit.label}</span>
                  <span className="nav-search-option-detail">{hit.detail}</span>
                </button>
              </li>
            ))
          )}
        </ul>
      ) : null}
    </div>
  )
}
