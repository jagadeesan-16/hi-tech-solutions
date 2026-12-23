import { describe, expect, it } from 'vitest'
import { buildGpayUpiUrl, buildTelUrl, buildWhatsAppUrl } from './settings-api'

describe('settings URL builders', () => {
  it('builds safe tel: links and rejects short strings', () => {
    expect(buildTelUrl('+91 98765 43210')).toBe('tel:+919876543210')
    expect(buildTelUrl('9876543210')).toBe('tel:9876543210')
    expect(buildTelUrl('12345')).toBeNull()
    expect(buildTelUrl(null)).toBeNull()
  })

  it('normalizes 10-digit Indian numbers for WhatsApp', () => {
    expect(buildWhatsAppUrl('9876543210')).toBe('https://wa.me/919876543210')
    expect(buildWhatsAppUrl('+91 98765 43210', 'Order HT-ORD-1')).toBe(
      'https://wa.me/919876543210?text=Order%20HT-ORD-1'
    )
    expect(buildWhatsAppUrl('abc')).toBeNull()
  })

  it('builds valid GPay UPI payment links with exact INR decimals', () => {
    const url = buildGpayUpiUrl({
      upiId: 'hitech@okaxis',
      businessName: 'HI-Tech Solutions',
      amountPaise: 149950,
      orderRef: 'HT-ORD-ABC12345',
    })
    expect(url).not.toBeNull()
    expect(url).toContain('upi://pay?')
    expect(url).toContain('pa=hitech%40okaxis')
    expect(url).toContain('am=1499.50')
    expect(url).toContain('cu=INR')
    expect(url).toContain('HT-ORD-ABC12345')

    expect(
      buildGpayUpiUrl({
        upiId: 'not-a-upi',
        businessName: 'HI-Tech Solutions',
        amountPaise: 10000,
        orderRef: 'HT-ORD-1',
      })
    ).toBeNull()
  })
})
