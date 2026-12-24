import { render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

afterEach(() => {
  vi.restoreAllMocks()
})

describe('App shell', () => {
  it('renders HI-Tech-IT-Solutions hero, primary CTAs, and logo without dev badges', () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('network down'))

    render(<App />)

    const main = screen.getByRole('main')
    expect(
      within(main).getByRole('heading', {
        level: 1,
        name: /practical tech accessories, repairs, and cctv/i,
      })
    ).toBeInTheDocument()
    expect(within(main).getByRole('link', { name: /shop accessories/i })).toBeInTheDocument()
    expect(within(main).getByRole('link', { name: /book service/i })).toBeInTheDocument()
    expect(screen.getAllByRole('img', { name: /hi-tech-it-solutions logo/i }).length).toBeGreaterThanOrEqual(1)
    expect(screen.queryByText(/development preview/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/api online/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/api offline/i)).not.toBeInTheDocument()
  })
})
