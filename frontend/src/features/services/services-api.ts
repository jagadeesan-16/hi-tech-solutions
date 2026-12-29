import { apiRequest } from '@/lib/api-client'

export type DeviceType = 'MOBILE' | 'LAPTOP' | 'DESKTOP_PC' | 'PC_BUILD' | 'EXCHANGE'
export type PropertyType = 'HOME' | 'SHOP' | 'OFFICE' | 'WAREHOUSE' | 'OTHER'

export interface RepairHistoryItem {
  from_status: string | null
  to_status: string
  note: string | null
  is_public: boolean
  created_at: string
}

export interface RepairPublicSummary {
  kind: 'repair'
  reference_no: string
  device_type: string
  brand: string
  model: string
  status: string
  created_at: string
  updated_at: string
  history: RepairHistoryItem[]
}

export interface RepairAdminRecord {
  id: string
  ticket_no: string
  device_type: string
  brand: string
  model: string
  issue_description: string
  customer_name: string
  customer_phone: string
  customer_email: string | null
  status: string
  confirmed_at: string
  created_at: string
  updated_at: string
  history: RepairHistoryItem[]
}

export interface QuotationLineItem {
  description: string
  quantity: number
  unit_price_paise: number
}

export interface QuotationRecord {
  id: string
  quote_no: string
  items: QuotationLineItem[]
  total_paise: number
  notes: string | null
  status: string
  accepted_at: string | null
  created_at: string
}

export interface CctvPublicSummary {
  kind: 'cctv'
  reference_no: string
  property_type: string
  camera_count: number
  site_city_area: string
  status: string
  created_at: string
  updated_at: string
  quotations: QuotationRecord[]
}

export interface CctvAdminRecord {
  id: string
  reference_no: string
  property_type: string
  camera_count: number
  site_city_area: string
  site_address: string
  notes: string | null
  customer_name: string
  customer_phone: string
  customer_email: string | null
  status: string
  confirmed_at: string
  created_at: string
  updated_at: string
  quotations: QuotationRecord[]
}

export type PaymentStatus = 'PENDING_VERIFICATION' | 'VERIFIED' | 'FAILED' | 'REFUNDED'

export interface GuestOrderPublicSummary {
  kind: 'order'
  reference_no: string
  product_name: string
  product_sku: string
  quantity: number
  unit_price_paise: number
  total_paise: number
  status: string
  payment_method: string
  payment_status: PaymentStatus | string
  created_at: string
  updated_at: string
}

export interface GuestOrderAdminRecord {
  id: string
  order_no: string
  product_id: string
  product_name: string
  product_sku: string
  unit_price_paise: number
  quantity: number
  total_paise: number
  customer_name: string
  customer_phone: string
  customer_email: string | null
  delivery_address: string
  notes: string | null
  status: string
  payment_method: string
  payment_status: PaymentStatus | string
  gpay_utr: string | null
  payment_verified_at: string | null
  confirmed_at: string
  created_at: string
  updated_at: string
}

export type TrackSummary = RepairPublicSummary | CctvPublicSummary | GuestOrderPublicSummary

export function submitGuestRepair(body: {
  device_type: DeviceType
  brand: string
  model: string
  issue_description: string
  customer_name: string
  customer_phone: string
  customer_email: string | null
  confirmed: true
}) {
  return apiRequest<RepairPublicSummary>('/repairs', { method: 'POST', body })
}

export function submitGuestCctv(body: {
  property_type: PropertyType
  camera_count: number
  site_city_area: string
  site_address: string
  notes: string | null
  customer_name: string
  customer_phone: string
  customer_email: string | null
  confirmed: true
}) {
  return apiRequest<CctvPublicSummary>('/cctv-requests', { method: 'POST', body })
}

export function submitGuestOrder(body: {
  product_id: string
  quantity: number
  customer_name: string
  customer_phone: string
  customer_email: string | null
  delivery_address: string
  notes: string | null
  idempotency_key: string
  confirmed: true
}) {
  return apiRequest<GuestOrderPublicSummary>('/orders/guest', { method: 'POST', body })
}

export interface GuestOrderBatchResponse {
  group_reference_no: string
  total_paise: number
  total_quantity: number
  payment_method: string
  payment_status: string
  orders: GuestOrderPublicSummary[]
}

export function submitGuestOrderBatch(body: {
  items: Array<{ product_id: string; quantity: number }>
  customer_name: string
  customer_phone: string
  customer_email: string | null
  delivery_address: string
  notes: string | null
  idempotency_key: string
  confirmed: true
}) {
  return apiRequest<GuestOrderBatchResponse>('/orders/guest/batch', { method: 'POST', body })
}

export function trackGuestRequest(body: { reference_no: string; phone: string }) {
  return apiRequest<TrackSummary>('/track', { method: 'POST', body })
}

export function acceptGuestQuotation(
  quotationId: string,
  body: { reference_no: string; phone: string; confirmed: true }
) {
  return apiRequest<QuotationRecord>(`/quotations/${quotationId}/accept`, { method: 'POST', body })
}

// --- Staff / Admin Operations ---

export function fetchStaffRepairs(signal?: AbortSignal) {
  return apiRequest<RepairAdminRecord[]>('/staff/repairs', { authenticated: true, signal })
}

export function updateStaffRepairStatus(
  repairId: string,
  body: { status: string; note: string | null; is_public: boolean }
) {
  return apiRequest<RepairAdminRecord>(`/staff/repairs/${repairId}/status`, {
    method: 'PATCH',
    authenticated: true,
    body,
  })
}

export function fetchStaffCctv(signal?: AbortSignal) {
  return apiRequest<CctvAdminRecord[]>('/staff/cctv-requests', { authenticated: true, signal })
}

export function updateStaffCctvStatus(cctvId: string, status: string) {
  return apiRequest<CctvAdminRecord>(`/staff/cctv-requests/${cctvId}/status`, {
    method: 'PATCH',
    authenticated: true,
    body: { status },
  })
}

export function createStaffQuotation(
  cctvId: string,
  body: { items: QuotationLineItem[]; notes: string | null }
) {
  return apiRequest<QuotationRecord>(`/staff/cctv-requests/${cctvId}/quotation`, {
    method: 'POST',
    authenticated: true,
    body,
  })
}

export function fetchStaffOrders(signal?: AbortSignal) {
  return apiRequest<GuestOrderAdminRecord[]>('/staff/orders', { authenticated: true, signal })
}

export function updateStaffOrderStatus(orderId: string, status: string) {
  return apiRequest<GuestOrderAdminRecord>(`/staff/orders/${orderId}/status`, {
    method: 'PATCH',
    authenticated: true,
    body: { status },
  })
}

export function verifyStaffOrderPayment(
  orderId: string,
  body: { payment_status: PaymentStatus; gpay_utr: string | null }
) {
  return apiRequest<GuestOrderAdminRecord>(`/staff/orders/${orderId}/payment`, {
    method: 'PATCH',
    authenticated: true,
    body,
  })
}

export function formatStatusLabel(status: string): string {
  return status.replaceAll('_', ' ')
}
