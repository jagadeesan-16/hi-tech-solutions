import { useQuery } from '@tanstack/react-query'
import { Loader2, Search, Smartphone } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { formatPriceINR } from '@/features/catalog/catalog-api'
import {
  buildGpayUpiUrl,
  fetchPublicSettings,
} from '@/features/settings/settings-api'
import {
  acceptGuestQuotation,
  formatStatusLabel,
  trackGuestRequest,
  type TrackSummary,
} from './services-api'
import { loadRecentReferences } from './recent-refs'

export function TrackRequestPage() {
  const [searchParams] = useSearchParams()
  const [refNo, setRefNo] = useState(searchParams.get('ref') ?? '')
  const [phone, setPhone] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<TrackSummary | null>(null)
  const [acceptConfirmId, setAcceptConfirmId] = useState<string | null>(null)
  const [acceptChecked, setAcceptChecked] = useState(false)
  const [recentRefs] = useState(() => loadRecentReferences())

  const settingsQuery = useQuery({
    queryKey: ['public-settings'],
    queryFn: ({ signal }) => fetchPublicSettings(signal),
    staleTime: 60_000,
  })

  const runLookup = async (e?: React.FormEvent) => {
    if (e) e.preventDefault()
    setError(null)
    setLoading(true)
    try {
      const data = await trackGuestRequest({ reference_no: refNo.trim(), phone: phone.trim() })
      setResult(data)
    } catch (err) {
      setResult(null)
      setError(err instanceof Error ? err.message : 'No matching request found.')
    } finally {
      setLoading(false)
    }
  }

  const handleAcceptQuote = async (quotationId: string) => {
    if (!acceptChecked) return
    setError(null)
    try {
      await acceptGuestQuotation(quotationId, {
        reference_no: refNo.trim(),
        phone: phone.trim(),
        confirmed: true,
      })
      setAcceptConfirmId(null)
      setAcceptChecked(false)
      await runLookup()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not accept quotation.')
    }
  }

  return (
    <section className="mx-auto max-w-2xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight text-foreground">Track Order or Service</h1>
      <p className="mt-2 text-sm text-muted-foreground">
        Enter your reference number (<code className="text-foreground">HT-REP-...</code>,{' '}
        <code className="text-foreground">HT-CCTV-...</code>, or{' '}
        <code className="text-foreground">HT-ORD-...</code>) and the matching phone number.
      </p>

      <Card className="mt-6">
        <CardContent className="pt-6">
          <form onSubmit={(e) => void runLookup(e)} className="grid gap-3 sm:grid-cols-3">
            <Input
              placeholder="HT-REP-XXXXXXXX"
              aria-label="Reference number"
              required
              value={refNo}
              onChange={(e) => setRefNo(e.target.value)}
            />
            <Input
              placeholder="Phone number"
              aria-label="Phone number"
              required
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
            <Button type="submit" disabled={loading}>
              {loading ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <Search className="size-4" aria-hidden="true" />}
              <span>Check Status</span>
            </Button>
          </form>
          {error ? (
            <p role="alert" className="mt-3 text-sm text-destructive">
              {error}
            </p>
          ) : null}
          {recentRefs.length > 0 ? (
            <div className="mt-4 border-t border-border/70 pt-3">
              <p className="text-xs font-medium text-muted-foreground">
                Recent references saved on this device (enter your matching phone number above):
              </p>
              <div className="mt-2 flex flex-wrap gap-2">
                {recentRefs.map((item) => (
                  <button
                    key={item.ref}
                    type="button"
                    onClick={() => setRefNo(item.ref)}
                    className="rounded-full border border-border bg-muted/50 px-3 py-1 font-mono text-xs text-foreground transition-colors hover:border-primary/60 hover:bg-accent"
                    title={item.label}
                  >
                    {item.ref}
                  </button>
                ))}
              </div>
            </div>
          ) : null}
        </CardContent>
      </Card>

      {result ? (
        <Card className="mt-6">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle className="font-mono">{result.reference_no}</CardTitle>
              <Badge>{formatStatusLabel(result.status)}</Badge>
            </div>
            <CardDescription>
              {result.kind === 'repair'
                ? `${formatStatusLabel(result.device_type)} — ${result.brand} ${result.model}`
                : result.kind === 'cctv'
                  ? `${result.property_type} • ${result.camera_count} cameras • ${result.site_city_area}`
                  : `${result.product_name} (${result.product_sku})`}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-sm">
            {result.kind === 'repair' ? (
              <ol className="space-y-2 border-l-2 border-border pl-4">
                {result.history.map((h, i) => (
                  <li key={i}>
                    <p className="font-medium text-foreground">{formatStatusLabel(h.to_status)}</p>
                    {h.note ? <p className="text-muted-foreground">{h.note}</p> : null}
                    <p className="text-xs text-muted-foreground">
                      {new Date(h.created_at).toLocaleString('en-IN')}
                    </p>
                  </li>
                ))}
              </ol>
            ) : result.kind === 'order' ? (
              <div className="space-y-3">
                <div className="space-y-1">
                  <p>Quantity: <strong>{result.quantity}</strong></p>
                  <p>Unit Price: <strong>{formatPriceINR(result.unit_price_paise)}</strong></p>
                  <p>Total: <strong>{formatPriceINR(result.total_paise)}</strong></p>
                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <span className="text-muted-foreground">Payment:</span>
                    <Badge variant="outline">{result.payment_method}</Badge>
                    <Badge
                      variant={
                        result.payment_status === 'VERIFIED'
                          ? 'default'
                          : result.payment_status === 'FAILED'
                            ? 'destructive'
                            : 'secondary'
                      }
                    >
                      {formatStatusLabel(result.payment_status)}
                    </Badge>
                  </div>
                </div>
                {result.payment_status === 'PENDING_VERIFICATION' ? (
                  <div className="space-y-2 rounded-lg border border-border bg-muted/40 p-3">
                    <div className="flex items-center gap-2 font-semibold text-foreground">
                      <Smartphone className="size-4 text-primary" aria-hidden="true" />
                      <span>Pay via Google Pay (GPay Only)</span>
                    </div>
                    {settingsQuery.data?.effective_gpay_number || settingsQuery.data?.gpay_upi_id ? (
                      <>
                        {settingsQuery.data.effective_gpay_number ? (
                          <p className="text-muted-foreground">
                            GPay Mobile:{' '}
                            <strong className="font-mono text-foreground">
                              {settingsQuery.data.effective_gpay_number}
                            </strong>
                          </p>
                        ) : null}
                        {settingsQuery.data.gpay_upi_id ? (
                          <p className="text-muted-foreground">
                            UPI ID:{' '}
                            <strong className="font-mono text-foreground">
                              {settingsQuery.data.gpay_upi_id}
                            </strong>
                          </p>
                        ) : null}
                        <p className="text-xs text-muted-foreground">
                          Reference note: <code className="text-foreground">{result.reference_no}</code>.
                          Status updates to <strong>VERIFIED</strong> after manual staff confirmation.
                        </p>
                        {buildGpayUpiUrl({
                          upiId: settingsQuery.data.gpay_upi_id,
                          businessName: settingsQuery.data.business_name,
                          amountPaise: result.total_paise,
                          orderRef: result.reference_no,
                        }) ? (
                          <a
                            href={
                              buildGpayUpiUrl({
                                upiId: settingsQuery.data.gpay_upi_id,
                                businessName: settingsQuery.data.business_name,
                                amountPaise: result.total_paise,
                                orderRef: result.reference_no,
                              }) ?? '#'
                            }
                            className="inline-flex h-8 items-center rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground hover:bg-primary/90"
                          >
                            Open GPay / UPI App
                          </a>
                        ) : null}
                      </>
                    ) : (
                      <p className="text-xs text-muted-foreground">
                        GPay payment number will be shared by HI-Tech-IT-Solutions before verification.
                      </p>
                    )}
                  </div>
                ) : null}
              </div>
            ) : result.quotations.length === 0 ? (
              <p className="text-muted-foreground">No quotation has been issued yet.</p>
            ) : (
              result.quotations.map((q) => (
                <div key={q.id} className="space-y-3 rounded-md border border-border p-4">
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-semibold">{q.quote_no}</span>
                    <Badge variant="outline">{q.status}</Badge>
                  </div>
                  <ul className="space-y-1 text-muted-foreground">
                    {q.items.map((item, idx) => (
                      <li key={idx} className="flex justify-between gap-2">
                        <span>{item.description} × {item.quantity}</span>
                        <span>{formatPriceINR(item.quantity * item.unit_price_paise)}</span>
                      </li>
                    ))}
                  </ul>
                  <p className="border-t border-border pt-2 font-semibold text-foreground">
                    Total: {formatPriceINR(q.total_paise)}
                  </p>
                  {q.notes ? <p className="text-xs text-muted-foreground">{q.notes}</p> : null}
                  {q.status === 'SENT' ? (
                    acceptConfirmId === q.id ? (
                      <div className="space-y-2 rounded-md bg-muted/50 p-3">
                        <label className="flex items-start gap-2 text-xs">
                          <input
                            type="checkbox"
                            checked={acceptChecked}
                            onChange={(e) => setAcceptChecked(e.target.checked)}
                          />
                          <span>I confirm acceptance of quotation {q.quote_no} for {formatPriceINR(q.total_paise)}.</span>
                        </label>
                        <div className="flex gap-2">
                          <Button size="sm" disabled={!acceptChecked} onClick={() => void handleAcceptQuote(q.id)}>
                            Confirm Acceptance
                          </Button>
                          <Button size="sm" variant="outline" onClick={() => setAcceptConfirmId(null)}>
                            Cancel
                          </Button>
                        </div>
                      </div>
                    ) : (
                      <Button size="sm" onClick={() => { setAcceptConfirmId(q.id); setAcceptChecked(false) }}>
                        Accept Quotation
                      </Button>
                    )
                  ) : null}
                </div>
              ))
            )}
          </CardContent>
        </Card>
      ) : null}
    </section>
  )
}
