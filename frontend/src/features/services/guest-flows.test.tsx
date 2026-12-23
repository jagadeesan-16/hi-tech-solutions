import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { BookRepairPage } from './BookRepairPage'
import { TrackRequestPage } from './TrackRequestPage'
import * as servicesApi from './services-api'

vi.mock('@/features/settings/settings-api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/features/settings/settings-api')>()
  return {
    ...actual,
    fetchPublicSettings: vi.fn().mockResolvedValue({
      business_name: 'HI-Tech Solutions',
      phone: '+91 98765 43210',
      whatsapp_number: null,
      effective_whatsapp: '+91 98765 43210',
      email: 'support@example.com',
      address: '12 Main Road',
      map_url: 'https://maps.google.com/?q=12+Main+Road',
      service_area: 'Local',
      working_hours: '16 hours daily (6 AM - 10 PM)',
      payment_method_only: 'GPAY',
      gpay_enabled: true,
      effective_gpay_number: '+91 98765 43210',
      gpay_upi_id: 'hitech@okaxis',
      gpay_note: 'Include order ref in note.',
      about_text: null,
      gst_number: null,
      warranty_policy: null,
      privacy_notice: null,
      terms_text: null,
      is_approved_for_public: true,
    }),
  }
})

function renderWithClient(ui: React.ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>
  )
}

describe('Guest E2E flows', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('enforces 2-step Review & Confirm checkbox before submitting a repair request', async () => {
    const spy = vi.spyOn(servicesApi, 'submitGuestRepair').mockResolvedValue({
      kind: 'repair',
      reference_no: 'HT-REP-TEST1234',
      device_type: 'MOBILE',
      brand: 'Samsung',
      model: 'Galaxy A55',
      status: 'SUBMITTED',
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      history: [],
    })

    renderWithClient(<BookRepairPage />)

    fireEvent.change(screen.getByLabelText(/brand/i), { target: { value: 'Samsung' } })
    fireEvent.change(screen.getByLabelText(/model/i), { target: { value: 'Galaxy A55' } })
    fireEvent.change(screen.getByLabelText(/issue description/i), {
      target: { value: 'Cracked screen after dropping on floor.' },
    })
    fireEvent.change(screen.getByLabelText(/your name/i), { target: { value: 'Arun Kumar' } })
    fireEvent.change(screen.getByLabelText(/phone number/i), { target: { value: '9876543210' } })
    fireEvent.click(screen.getByRole('button', { name: /review & confirm/i }))

    // Step 2: submit button must remain disabled until confirmation checkbox is checked.
    const submitBtn = await screen.findByRole('button', { name: /confirm & submit repair/i })
    expect(submitBtn).toBeDisabled()
    expect(spy).not.toHaveBeenCalled()

    fireEvent.click(screen.getByRole('checkbox'))
    expect(submitBtn).toBeEnabled()
    fireEvent.click(submitBtn)

    await waitFor(() => {
      expect(spy).toHaveBeenCalledWith(
        expect.objectContaining({
          device_type: 'MOBILE',
          brand: 'Samsung',
          model: 'Galaxy A55',
          confirmed: true,
        })
      )
    })
    expect(await screen.findByText('HT-REP-TEST1234')).toBeInTheDocument()
  })

  it('tracks a guest order and displays dynamic GPay-only payment box while pending verification', async () => {
    vi.spyOn(servicesApi, 'trackGuestRequest').mockResolvedValue({
      kind: 'order',
      reference_no: 'HT-ORD-TEST9999',
      product_name: 'Fast Charger 65W',
      product_sku: 'CHG-65W',
      quantity: 2,
      unit_price_paise: 120000,
      total_paise: 240000,
      status: 'PENDING',
      payment_method: 'GPAY',
      payment_status: 'PENDING_VERIFICATION',
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    })

    renderWithClient(<TrackRequestPage />)

    fireEvent.change(screen.getByLabelText(/reference number/i), {
      target: { value: 'HT-ORD-TEST9999' },
    })
    fireEvent.change(screen.getByLabelText(/phone number/i), { target: { value: '9876543210' } })
    fireEvent.click(screen.getByRole('button', { name: /check status/i }))

    expect((await screen.findAllByText('HT-ORD-TEST9999')).length).toBeGreaterThanOrEqual(1)
    expect(screen.getByText('GPAY')).toBeInTheDocument()
    expect(screen.getByText(/PENDING VERIFICATION/i)).toBeInTheDocument()
    expect(await screen.findByText(/Pay via Google Pay \(GPay Only\)/i)).toBeInTheDocument()
    expect(await screen.findByText('+91 98765 43210')).toBeInTheDocument()
    expect(await screen.findByText('hitech@okaxis')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /open gpay \/ upi app/i })).toHaveAttribute(
      'href',
      expect.stringContaining('upi://pay?')
    )
  })
})
