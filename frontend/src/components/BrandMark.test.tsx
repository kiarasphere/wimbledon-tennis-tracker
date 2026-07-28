import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { BrandMark } from './BrandMark'

describe('BrandMark', () => {
  it('uses US Open theme colors instead of Wimbledon greens', () => {
    const { container } = render(<BrandMark />)
    const markup = container.innerHTML

    expect(markup).toContain('#00b4e4')
    expect(markup).toContain('#0a2a6b')
    expect(markup).toContain('#ff9f6b')
    expect(markup).not.toContain('#1f9a55')
    expect(markup).not.toContain('#0d4a2c')
    expect(markup).not.toContain('#b8f0cc')
  })
})
