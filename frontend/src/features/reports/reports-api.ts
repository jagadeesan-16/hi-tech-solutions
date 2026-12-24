import { apiRequest } from '@/lib/api-client'
import { publicEnv } from '@/lib/env'
import { getSupabaseClient } from '@/lib/supabase'

export interface TopProductRow {
  product_name: string
  product_sku: string
  units_sold: number
  orders_count: number
  total_paise: number
}

export interface OrderReportRow {
  id: string
  order_no: string
  customer_name: string
  customer_phone: string
  customer_email: string | null
  delivery_address: string
  product_name: string
  product_sku: string
  quantity: number
  unit_price_paise: number
  total_paise: number
  status: string
  payment_method: string
  payment_status: string
  gpay_utr: string | null
  payment_verified_at: string | null
  created_at: string
}

export interface ReportsSummary {
  total_orders: number
  verified_orders: number
  pending_verification_orders: number
  verified_revenue_paise: number
  pending_revenue_paise: number
  unique_customers: number
  total_repairs: number
  open_repairs: number
  total_cctv_requests: number
  total_products: number
  low_stock_products: number
  top_products: TopProductRow[]
  recent_orders: OrderReportRow[]
}

function buildFilterQuery(params: {
  fromDate?: string
  toDate?: string
  paymentStatus?: string
}): string {
  const qs = new URLSearchParams()
  if (params.fromDate) qs.set('from_date', params.fromDate)
  if (params.toDate) qs.set('to_date', params.toDate)
  if (params.paymentStatus) qs.set('payment_status', params.paymentStatus)
  const str = qs.toString()
  return str ? `?${str}` : ''
}

export function fetchReportsSummary(
  params: { fromDate?: string; toDate?: string },
  signal?: AbortSignal
) {
  return apiRequest<ReportsSummary>(
    `/admin/reports/summary${buildFilterQuery({ fromDate: params.fromDate, toDate: params.toDate })}`,
    { authenticated: true, signal }
  )
}

export async function downloadReportCsv(
  kind: 'orders' | 'customers' | 'repairs' | 'cctv',
  params: { fromDate?: string; toDate?: string; paymentStatus?: string }
): Promise<void> {
  const supabase = getSupabaseClient()
  const session = supabase ? (await supabase.auth.getSession()).data.session : null
  const token = session?.access_token
  if (!token) {
    throw new Error('Please sign in again to download reports.')
  }

  const base = publicEnv.apiBaseUrl
  const url = `${base}/admin/reports/export/${kind}.csv${buildFilterQuery(params)}`
  const resp = await fetch(url, {
    method: 'GET',
    headers: { Authorization: `Bearer ${token}` },
  })
  if (!resp.ok) {
    throw new Error('Could not download report right now. Please try again.')
  }

  const blob = await resp.blob()
  const disposition = resp.headers.get('content-disposition') ?? ''
  const match = /filename="([^"]+)"/.exec(disposition)
  const filename = match?.[1] ?? `hitech-${kind}-report.csv`

  const objectUrl = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = objectUrl
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(objectUrl)
}
