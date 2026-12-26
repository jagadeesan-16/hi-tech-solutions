import { describe, expect, it } from 'vitest'
import { parseCsvMatrix, parseProductsCsv } from './csv-import'

describe('bulk product CSV parser', () => {
  it('handles quoted commas, escaped quotes, and BOM', () => {
    const matrix = parseCsvMatrix('\uFEFF"Product Name","Price (INR)"\n"Case, ""Pro""",499')
    expect(matrix).toEqual([
      ['Product Name', 'Price (INR)'],
      ['Case, "Pro"', '499'],
    ])
  })

  it('parses valid rows and flags bad rows without crashing', () => {
    const csv = [
      'Product Name,Category,SKU (Optional),Price (INR),Stock,Published (yes/no)',
      '65W Charger,Chargers,,899.50,10,yes',
      'Bad Item,Cases,SKU-2,abc,-3,no',
      'Samsung A55 Glass,Tempered Glass,TG-A55,199,25,no',
    ].join('\n')

    const { rows, headerError } = parseProductsCsv(csv)
    expect(headerError).toBeNull()
    expect(rows).toHaveLength(3)

    expect(rows[0].error).toBeNull()
    expect(rows[0].price_paise).toBe(89950)
    expect(rows[0].sku).toBeNull()
    expect(rows[0].is_published).toBe(true)

    expect(rows[1].error).toContain('Invalid price')
    expect(rows[1].error).toContain('Stock must be 0 or higher')

    expect(rows[2].error).toBeNull()
    expect(rows[2].sku).toBe('TG-A55')
    expect(rows[2].is_published).toBe(false)
  })

  it('returns clear error when required columns are missing', () => {
    const { headerError } = parseProductsCsv('Foo,Bar\n1,2')
    expect(headerError).toContain('Product Name')
  })
})
