import { apiRequest } from '@/lib/api-client'

export interface PublicBusinessSettings {
  business_name: string
  phone: string | null
  whatsapp_number: string | null
  effective_whatsapp: string | null
  email: string | null
  address: string | null
  map_url: string | null
  service_area: string | null
  working_hours: string
  payment_method_only: 'GPAY'
  gpay_enabled: boolean
  effective_gpay_number: string | null
  gpay_upi_id: string | null
  gpay_note: string | null
  about_text: string | null
  gst_number: string | null
  warranty_policy: string | null
  privacy_notice: string | null
  terms_text: string | null
  is_approved_for_public: boolean
}

export interface AdminBusinessSettings extends PublicBusinessSettings {
  gpay_number: string | null
  updated_at: string | null
}

export function fetchPublicSettings(signal?: AbortSignal) {
  return apiRequest<PublicBusinessSettings>('/public/settings', { signal })
}

export function fetchAdminSettings(signal?: AbortSignal) {
  return apiRequest<AdminBusinessSettings>('/admin/settings', { authenticated: true, signal })
}

export function updateAdminSettings(
  body: Partial<Omit<AdminBusinessSettings, 'effective_whatsapp' | 'effective_gpay_number' | 'payment_method_only' | 'updated_at'>>
) {
  return apiRequest<AdminBusinessSettings>('/admin/settings', {
    method: 'PATCH',
    authenticated: true,
    body,
  })
}

export interface TestEmailResult {
  sent: boolean
  recipient: string
}

export function sendAdminTestEmail() {
  return apiRequest<TestEmailResult>('/admin/settings/test-email', {
    method: 'POST',
    authenticated: true,
  })
}

export function sanitizeDigits(raw: string | null | undefined): string {
  return (raw ?? '').replace(/\D+/g, '')
}

export function buildTelUrl(phone: string | null | undefined): string | null {
  const digits = sanitizeDigits(phone)
  if (digits.length < 10) return null
  return `tel:${phone?.trim().startsWith('+') ? '+' : ''}${digits}`
}

export function buildWhatsAppUrl(phone: string | null | undefined, message?: string): string | null {
  let digits = sanitizeDigits(phone)
  if (digits.length < 10) return null
  if (digits.length === 10) digits = `91${digits}`
  const qs = message ? `?text=${encodeURIComponent(message)}` : ''
  return `https://wa.me/${digits}${qs}`
}

export function buildGpayUpiUrl(params: {
  upiId: string | null | undefined
  businessName: string
  amountPaise: number
  orderRef: string
}): string | null {
  const pa = params.upiId?.trim()
  if (!pa || !pa.includes('@')) return null
  const am = (params.amountPaise / 100).toFixed(2)
  const sp = new URLSearchParams({
    pa,
    pn: params.businessName,
    am,
    cu: 'INR',
    tn: `HI-Tech-IT-Solutions ${params.orderRef}`,
  })
  return `upi://pay?${sp.toString()}`
}
