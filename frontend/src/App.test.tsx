import { render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

afterEach(() => {
  vi.restoreAllMocks()
})

describe('App shell', () => {
  it('renders HI-Tech Solutions hero, primary CTAs, and honest API offline badge', async () => {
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
    expect(screen.getAllByRole('img', { name: /hi-tech solutions logo/i }).length).toBeGreaterThanOrEqual(1)
    expect(await within(main).findByText('API Offline')).toBeInTheDocument()
  })
})
