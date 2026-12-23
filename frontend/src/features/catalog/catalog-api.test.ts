import { describe, expect, it } from 'vitest'
import { formatPriceINR, getAvailabilityMeta, rupeesToPaise } from './catalog-api'

describe('catalog price helpers', () => {
  it('converts INR rupee strings safely to integer paise', () => {
    expect(rupeesToPaise('499')).toBe(49900)
    expect(rupeesToPaise('499.5')).toBe(49950)
    expect(rupeesToPaise('1,299.75')).toBe(129975)
    expect(rupeesToPaise('0')).toBe(0)
    expect(rupeesToPaise('-10')).toBeNull()
    expect(rupeesToPaise('12.345')).toBeNull()
    expect(rupeesToPaise('abc')).toBeNull()
  })

  it('formats paise as INR currency', () => {
    expect(formatPriceINR(49900)).toContain('499.00')
    expect(formatPriceINR(129950)).toContain('1,299.50')
  })

  it('maps availability states cleanly', () => {
    expect(getAvailabilityMeta('in_stock').label).toBe('In stock')
    expect(getAvailabilityMeta('low_stock').label).toBe('Low stock')
    expect(getAvailabilityMeta('out_of_stock').label).toBe('Out of stock')
    expect(getAvailabilityMeta('check_availability').label).toBe('Check availability')
  })
})
