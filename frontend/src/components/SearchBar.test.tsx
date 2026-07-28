import { useState } from 'react'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { SearchBar } from './SearchBar'

function ControlledSearchBar() {
  const [value, setValue] = useState('')
  return <SearchBar value={value} onChange={setValue} />
}

describe('SearchBar', () => {
  it('renders an accessible search input', () => {
    render(<SearchBar value="" onChange={() => undefined} />)

    expect(screen.getByRole('searchbox', { name: 'Search players' })).toBeInTheDocument()
  })

  it('updates the input value as the user types', async () => {
    const user = userEvent.setup()
    render(<ControlledSearchBar />)

    const input = screen.getByRole('searchbox', { name: 'Search players' })
    await user.type(input, 'sin')

    expect(input).toHaveValue('sin')
  })
})
