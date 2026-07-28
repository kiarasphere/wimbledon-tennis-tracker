interface SearchBarProps {
  value: string
  onChange: (value: string) => void
  label?: string
  placeholder?: string
  id?: string
}

export function SearchBar({
  value,
  onChange,
  label = 'Search players',
  placeholder = 'Search by name or country…',
  id = 'player-search',
}: SearchBarProps) {
  return (
    <div className="search-bar">
      <label className="search-bar-label" htmlFor={id}>
        {label}
      </label>
      <input
        id={id}
        type="search"
        className="search-bar-input"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        autoComplete="off"
        spellCheck={false}
      />
    </div>
  )
}
