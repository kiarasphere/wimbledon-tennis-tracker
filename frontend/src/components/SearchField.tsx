interface SearchFieldProps {
  value: string
  onChange: (value: string) => void
  placeholder?: string
  label?: string
  id?: string
}

export function SearchField({
  value,
  onChange,
  placeholder = 'Search players…',
  label = 'Search rankings',
  id = 'rankings-search',
}: SearchFieldProps) {
  return (
    <div className="search-field">
      <label className="visually-hidden" htmlFor={id}>
        {label}
      </label>
      <input
        id={id}
        type="search"
        className="search-field-input"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        autoComplete="off"
        spellCheck={false}
      />
      {value ? (
        <button
          type="button"
          className="search-field-clear"
          onClick={() => onChange('')}
          aria-label="Clear search"
        >
          Clear
        </button>
      ) : null}
    </div>
  )
}
