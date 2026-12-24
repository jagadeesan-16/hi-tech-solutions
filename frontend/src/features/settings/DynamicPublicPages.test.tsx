import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { AboutPage, ContactPage, PrivacyPage, TermsPage } from './DynamicPublicPages'
import * as settingsApi from './settings-api'

function renderPage(ui: React.ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>
  )
}

describe('DynamicPublicPages', () => {
  it('renders dynamic contact, 16-hr schedule, and GPay-only info when configured', async () => {
    vi.spyOn(settingsApi, 'fetchPublicSettings').mockResolvedValue({
      business_name: 'HI-Tech Solutions',
      phone: '+91 98765 43210',
      whatsapp_number: null,
      effective_whatsapp: '+91 98765 43210',
      email: 'hello@hitech.test',
      address: '45 Anna Salai',
      map_url: 'https://maps.google.com/?q=45+Anna+Salai',
      service_area: 'Chennai',
      working_hours: '16 hours daily (6 AM - 10 PM)',
      payment_method_only: 'GPAY',
      gpay_enabled: true,
      effective_gpay_number: '+91 98765 43210',
      gpay_upi_id: 'hitech@okicici',
      gpay_note: 'Verify name before paying.',
      about_text: 'Trusted repair & CCTV center.',
      gst_number: '33ABCDE1234F1Z5',
      warranty_policy: '30-day service warranty on replaced parts.',
      privacy_notice: 'Approved privacy notice text.',
      terms_text: 'Approved terms of service text.',
      is_approved_for_public: true,
    })

    renderPage(<ContactPage />)
    expect((await screen.findAllByText(/GPay Only/i)).length).toBeGreaterThanOrEqual(1)
    expect(screen.getAllByText('+91 98765 43210').length).toBeGreaterThanOrEqual(2)
    expect(screen.getByText('16 hours daily (6 AM - 10 PM)')).toBeInTheDocument()
    expect(screen.getByText('hitech@okicici')).toBeInTheDocument()
    expect(screen.getByText('45 Anna Salai')).toBeInTheDocument()
  })

  it('shows honest placeholders when business settings are not yet filled', async () => {
    vi.spyOn(settingsApi, 'fetchPublicSettings').mockResolvedValue({
      business_name: 'HI-Tech Solutions',
      phone: null,
      whatsapp_number: null,
      effective_whatsapp: null,
      email: null,
      address: null,
      map_url: null,
      service_area: null,
      working_hours: '16 hours daily (set exact opening–closing times in Admin Settings)',
      payment_method_only: 'GPAY',
      gpay_enabled: true,
      effective_gpay_number: null,
      gpay_upi_id: null,
      gpay_note: null,
      about_text: null,
      gst_number: null,
      warranty_policy: null,
      privacy_notice: null,
      terms_text: null,
      is_approved_for_public: false,
    })

    renderPage(
      <>
        <AboutPage />
        <PrivacyPage />
        <TermsPage />
      </>
    )

    expect(await screen.findByRole('heading', { name: /privacy notice/i })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: /terms of service/i })).toBeInTheDocument()
    expect(screen.queryByText(/admin settings/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/draft pending owner review/i)).not.toBeInTheDocument()
    expect(screen.getAllByText(/Google Pay \(GPay\) Only/i).length).toBeGreaterThanOrEqual(1)
    expect(screen.getByText(/16 hours daily/i)).toBeInTheDocument()
  })
})
