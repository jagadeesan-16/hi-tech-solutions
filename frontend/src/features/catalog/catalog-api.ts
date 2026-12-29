import { apiRequest } from '@/lib/api-client'
import { publicEnv } from '@/lib/env'

export type AvailabilityStatus = 'in_stock' | 'low_stock' | 'out_of_stock' | 'check_availability'
export type ProductSort = 'newest' | 'price_asc' | 'price_desc' | 'name_asc'
export type ProductGroup = 'accessories' | 'audio-glass' | 'refurbished'

export interface Category {
  id: string
  name: string
  slug: string
  description: string | null
  sort_order: number
  is_active: boolean
}

export interface ProductImage {
  id: string
  url: string
  mime_type: string
  size_bytes: number
  alt_text: string | null
  is_primary: boolean
  sort_order: number
}

export interface PublicProduct {
  id: string
  name: string
  slug: string
  sku: string
  category: Category | null
  description: string | null
  compatibility: string | null
  price_paise: number
  track_inventory: boolean
  availability: AvailabilityStatus
  is_featured: boolean
  images: ProductImage[]
}

export interface AdminProduct extends PublicProduct {
  stock_quantity: number
  reserved_quantity: number
  available_quantity: number
  is_published: boolean
  is_archived: boolean
  created_at: string
  updated_at: string
}

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  limit: number
  offset: number
}

const inrFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

export function formatPriceINR(pricePaise: number): string {
  return inrFormatter.format(pricePaise / 100)
}

export function resolveImageUrl(path: string): string {
  if (path.startsWith('http://') || path.startsWith('https://')) {
    return path
  }
  const apiOrigin = publicEnv.apiBaseUrl.replace(/\/api\/v1\/?$/, '')
  return `${apiOrigin}${path.startsWith('/') ? path : `/${path}`}`
}

export function getAvailabilityMeta(status: AvailabilityStatus): {
  label: string
  variant: 'default' | 'secondary' | 'destructive' | 'outline'
} {
  switch (status) {
    case 'in_stock':
      return { label: 'In stock', variant: 'default' }
    case 'low_stock':
      return { label: 'Low stock', variant: 'secondary' }
    case 'out_of_stock':
      return { label: 'Out of stock', variant: 'destructive' }
    case 'check_availability':
      return { label: 'Check availability', variant: 'outline' }
  }
}

export function rupeesToPaise(raw: string): number | null {
  const cleaned = raw.trim().replaceAll(',', '')
  if (!/^\d+(?:\.\d{1,2})?$/.test(cleaned)) {
    return null
  }
  const [whole, frac = ''] = cleaned.split('.')
  const padded = (frac + '00').slice(0, 2)
  return Number(whole) * 100 + Number(padded)
}

// --- Public API ---

export function fetchPublicCategories(signal?: AbortSignal) {
  return apiRequest<Category[]>('/categories', { signal })
}

export function fetchPublicProducts(
  params: {
    q?: string
    category?: string
    group?: ProductGroup
    featured?: boolean
    sort?: ProductSort
    limit?: number
    offset?: number
  },
  signal?: AbortSignal
) {
  const sp = new URLSearchParams()
  if (params.q?.trim()) sp.set('q', params.q.trim())
  if (params.category) sp.set('category', params.category)
  if (params.group) sp.set('group', params.group)
  if (params.featured) sp.set('featured', 'true')
  if (params.sort) sp.set('sort', params.sort)
  if (params.limit !== undefined) sp.set('limit', String(params.limit))
  if (params.offset !== undefined) sp.set('offset', String(params.offset))
  const qs = sp.toString()
  return apiRequest<PaginatedResponse<PublicProduct>>(`/products${qs ? `?${qs}` : ''}`, { signal })
}

export function fetchPublicProduct(slug: string, signal?: AbortSignal) {
  return apiRequest<PublicProduct>(`/products/${encodeURIComponent(slug)}`, { signal })
}

// --- Admin API ---

export function fetchAdminCategories(signal?: AbortSignal) {
  return apiRequest<Category[]>('/admin/categories', { authenticated: true, signal })
}

export function createAdminCategory(body: { name: string; description?: string; sort_order?: number }) {
  return apiRequest<Category>('/admin/categories', {
    method: 'POST',
    authenticated: true,
    body,
  })
}

export function fetchAdminProducts(params: { q?: string; limit?: number; offset?: number }, signal?: AbortSignal) {
  const sp = new URLSearchParams()
  if (params.q?.trim()) sp.set('q', params.q.trim())
  if (params.limit !== undefined) sp.set('limit', String(params.limit))
  if (params.offset !== undefined) sp.set('offset', String(params.offset))
  const qs = sp.toString()
  return apiRequest<PaginatedResponse<AdminProduct>>(`/admin/products${qs ? `?${qs}` : ''}`, {
    authenticated: true,
    signal,
  })
}

export function createAdminProduct(body: {
  name: string
  sku: string
  category_id: string | null
  description: string | null
  compatibility: string | null
  price_paise: number
  stock_quantity: number
  track_inventory: boolean
  is_published: boolean
  is_featured: boolean
}) {
  return apiRequest<AdminProduct>('/admin/products', {
    method: 'POST',
    authenticated: true,
    body,
  })
}

export function updateAdminProduct(
  productId: string,
  body: Partial<{
    name: string
    sku: string
    category_id: string | null
    description: string | null
    compatibility: string | null
    price_paise: number
    track_inventory: boolean
    is_published: boolean
    is_featured: boolean
    is_archived: boolean
  }>
) {
  return apiRequest<AdminProduct>(`/admin/products/${productId}`, {
    method: 'PATCH',
    authenticated: true,
    body,
  })
}

export function archiveAdminProduct(productId: string) {
  return apiRequest<AdminProduct>(`/admin/products/${productId}`, {
    method: 'DELETE',
    authenticated: true,
  })
}

export function adjustAdminInventory(body: {
  product_id: string
  delta_quantity: number
  reason: string
}) {
  return apiRequest('/admin/inventory/adjustments', {
    method: 'POST',
    authenticated: true,
    body,
  })
}

export function uploadAdminProductImage(productId: string, file: File, altText?: string) {
  const form = new FormData()
  form.append('file', file)
  if (altText?.trim()) {
    form.append('alt_text', altText.trim())
  }
  return apiRequest<ProductImage>(`/admin/products/${productId}/images`, {
    method: 'POST',
    authenticated: true,
    body: form,
    timeoutMs: 30_000,
  })
}

export function deleteAdminProductImage(productId: string, imageId: string) {
  return apiRequest<void>(`/admin/products/${productId}/images/${imageId}`, {
    method: 'DELETE',
    authenticated: true,
  })
}

export interface BulkImportItemPayload {
  name: string
  category_name: string | null
  sku: string | null
  price_paise: number
  stock_quantity: number
  compatibility: string | null
  description: string | null
  is_published: boolean
}

export interface BulkImportResponse {
  created_count: number
  skipped_count: number
  error_count: number
  results: Array<{
    row_number: number
    name: string
    sku: string | null
    status: 'created' | 'skipped_duplicate' | 'error'
    message: string
  }>
}

export function bulkImportAdminProducts(items: BulkImportItemPayload[]) {
  return apiRequest<BulkImportResponse>('/admin/products/bulk-import', {
    method: 'POST',
    authenticated: true,
    body: { items },
  })
}

export function duplicateAdminProduct(
  productId: string,
  body: {
    name: string
    sku?: string | null
    price_paise?: number | null
    stock_quantity: number
    copy_image: boolean
    is_published: boolean
  }
) {
  return apiRequest<AdminProduct>(`/admin/products/${productId}/duplicate`, {
    method: 'POST',
    authenticated: true,
    body,
  })
}

export interface OptimizeImagesResponse {
  optimized_count: number
  skipped_count: number
  remaining_count: number
  saved_bytes: number
}

export function optimizeAdminProductImages(body: { batch_size?: number; min_bytes?: number } = {}) {
  return apiRequest<OptimizeImagesResponse>('/admin/products/optimize-images', {
    method: 'POST',
    authenticated: true,
    body: {
      batch_size: body.batch_size ?? 8,
      min_bytes: body.min_bytes ?? 250_000,
    },
    timeoutMs: 60_000,
  })
}
