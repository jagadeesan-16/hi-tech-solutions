import { rupeesToPaise } from './catalog-api'

export interface ParsedBulkRow {
  rowNumber: number
  name: string
  category_name: string | null
  sku: string | null
  price_rupees: string
  price_paise: number | null
  stock_quantity: number
  compatibility: string | null
  description: string | null
  is_published: boolean
  error: string | null
}

const TEMPLATE_HEADERS = [
  'Product Name',
  'Category',
  'SKU (Optional)',
  'Price (INR)',
  'Stock',
  'Compatibility (Optional)',
  'Description (Optional)',
  'Published (yes/no)',
]

export function downloadProductTemplateCsv(): void {
  const sampleRows = [
    ['65W USB-C Fast Charger', 'Chargers', '', '899', '15', 'Universal USB-C', 'Fast charging adapter', 'yes'],
    ['Samsung A55 Tempered Glass', 'Tempered Glass', 'TG-SAM-A55', '199', '30', 'Samsung Galaxy A55', 'Edge-to-edge glass', 'yes'],
  ]
  const escape = (val: string) => (/[",\n]/.test(val) ? `"${val.replaceAll('"', '""')}"` : val)
  const csv =
    '\ufeff' +
    [TEMPLATE_HEADERS, ...sampleRows].map((row) => row.map(escape).join(',')).join('\r\n') +
    '\r\n'

  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = 'hitech-product-import-template.csv'
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

/** RFC-4180 compliant CSV line tokenizer (supports quoted commas & escaped quotes). */
export function parseCsvMatrix(text: string): string[][] {
  const clean = text.replace(/^\uFEFF/, '')
  const rows: string[][] = []
  let row: string[] = []
  let field = ''
  let inQuotes = false

  for (let i = 0; i < clean.length; i++) {
    const ch = clean[i]
    const next = clean[i + 1]

    if (inQuotes) {
      if (ch === '"' && next === '"') {
        field += '"'
        i++
      } else if (ch === '"') {
        inQuotes = false
      } else {
        field += ch
      }
      continue
    }

    if (ch === '"') {
      inQuotes = true
    } else if (ch === ',') {
      row.push(field.trim())
      field = ''
    } else if (ch === '\r' && next === '\n') {
      row.push(field.trim())
      rows.push(row)
      row = []
      field = ''
      i++
    } else if (ch === '\n' || ch === '\r') {
      row.push(field.trim())
      rows.push(row)
      row = []
      field = ''
    } else {
      field += ch
    }
  }

  if (field.length > 0 || row.length > 0) {
    row.push(field.trim())
    rows.push(row)
  }

  return rows.filter((r) => r.some((cell) => cell.length > 0))
}

function normalizeHeader(header: string): string {
  return header.toLowerCase().replace(/[^a-z0-9]/g, '')
}

function findColumn(headers: string[], candidates: string[]): number {
  return headers.findIndex((h) => candidates.some((c) => h.includes(c)))
}

function parseBool(raw: string): boolean {
  return ['yes', 'y', 'true', '1', 'published', 'live'].includes(raw.trim().toLowerCase())
}

export function parseProductsCsv(text: string): { rows: ParsedBulkRow[]; headerError: string | null } {
  const matrix = parseCsvMatrix(text)
  if (matrix.length < 2) {
    return { rows: [], headerError: 'The CSV file needs a header row and at least one product row.' }
  }

  const headers = matrix[0].map(normalizeHeader)
  const nameIdx = findColumn(headers, ['productname', 'name', 'title'])
  const priceIdx = findColumn(headers, ['price'])
  const catIdx = findColumn(headers, ['category'])
  const skuIdx = findColumn(headers, ['sku', 'code'])
  const stockIdx = findColumn(headers, ['stock', 'qty', 'quantity'])
  const compatIdx = findColumn(headers, ['compat', 'model'])
  const descIdx = findColumn(headers, ['desc', 'details'])
  const pubIdx = findColumn(headers, ['publish', 'active', 'live', 'status'])

  if (nameIdx === -1 || priceIdx === -1) {
    return {
      rows: [],
      headerError: 'Missing required columns. Download the template and keep "Product Name" and "Price (INR)".',
    }
  }

  const parsed: ParsedBulkRow[] = []
  const dataRows = matrix.slice(1, 251)

  for (let i = 0; i < dataRows.length; i++) {
    const r = dataRows[i]
    const name = (r[nameIdx] ?? '').trim()
    const rawPrice = (r[priceIdx] ?? '').replace(/[₹,]/g, '').trim()
    const rawStock = stockIdx >= 0 ? (r[stockIdx] ?? '').trim() : '0'
    const pricePaise = rawPrice ? rupeesToPaise(rawPrice) : null
    const stockNum = rawStock === '' ? 0 : Number(rawStock)

    const errors: string[] = []
    if (name.length < 2) errors.push('Name is required')
    if (pricePaise === null) errors.push('Invalid price')
    if (!Number.isInteger(stockNum) || stockNum < 0) errors.push('Stock must be 0 or higher')

    parsed.push({
      rowNumber: i + 2,
      name,
      category_name: catIdx >= 0 && r[catIdx] ? r[catIdx].trim() : null,
      sku: skuIdx >= 0 && r[skuIdx] ? r[skuIdx].trim() : null,
      price_rupees: rawPrice,
      price_paise: pricePaise,
      stock_quantity: Number.isInteger(stockNum) && stockNum >= 0 ? stockNum : 0,
      compatibility: compatIdx >= 0 && r[compatIdx] ? r[compatIdx].trim() : null,
      description: descIdx >= 0 && r[descIdx] ? r[descIdx].trim() : null,
      is_published: pubIdx >= 0 && r[pubIdx] ? parseBool(r[pubIdx]) : false,
      error: errors.length > 0 ? errors.join('; ') : null,
    })
  }

  return { rows: parsed, headerError: null }
}
