import { useState } from 'react'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { SearchField } from './SearchField'

describe('SearchField', () => {
  it('renders an accessible search input', () => {
    render(<SearchField value="" onChange={() => undefined} />)

    expect(screen.getByRole('searchbox', { name: 'Search rankings' })).toBeInTheDocument()
  })

  it('calls onChange when the user types', async () => {
    const user = userEvent.setup()
    const onChange = vi.fn()

    function Harness() {
      const [value, setValue] = useState('')
      return (
        <SearchField
          value={value}
          onChange={(next) => {
            onChange(next)
            setValue(next)
          }}
        />
      )
    }

    render(<Harness />)

    await user.type(screen.getByRole('searchbox'), 'sin')

    expect(onChange).toHaveBeenLastCalledWith('sin')
  })

  it('shows a clear button when there is a value', async () => {
    const user = userEvent.setup()
    const onChange = vi.fn()
    render(<SearchField value="Sinner" onChange={onChange} />)

    await user.click(screen.getByRole('button', { name: 'Clear search' }))
    expect(onChange).toHaveBeenCalledWith('')
  })
})
