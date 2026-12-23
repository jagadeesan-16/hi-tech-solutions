import { CheckCircle2, Loader2 } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { submitGuestCctv, type CctvPublicSummary, type PropertyType } from './services-api'

export function RequestQuotationPage() {
  const [step, setStep] = useState<'form' | 'confirm' | 'done'>('form')
  const [propertyType, setPropertyType] = useState<PropertyType>('SHOP')
  const [cameraCount, setCameraCount] = useState('4')
  const [cityArea, setCityArea] = useState('')
  const [address, setAddress] = useState('')
  const [notes, setNotes] = useState('')
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [email, setEmail] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [created, setCreated] = useState<CctvPublicSummary | null>(null)

  const goToConfirm = (e: React.FormEvent) => {
    e.preventDefault()
    const count = Number(cameraCount)
    if (!Number.isInteger(count) || count < 1 || count > 200) {
      setError('Enter a camera count between 1 and 200.')
      return
    }
    if (!cityArea.trim() || address.trim().length < 8 || name.trim().length < 2 || phone.trim().length < 10) {
      setError('Please complete all required fields.')
      return
    }
    setError(null)
    setConfirmed(false)
    setStep('confirm')
  }

  const handleConfirmSubmit = async () => {
    if (!confirmed) {
      setError('Please confirm your inquiry details before submitting.')
      return
    }
    setError(null)
    setSubmitting(true)
    try {
      const result = await submitGuestCctv({
        property_type: propertyType,
        camera_count: Number(cameraCount),
        site_city_area: cityArea.trim(),
        site_address: address.trim(),
        notes: notes.trim() || null,
        customer_name: name.trim(),
        customer_phone: phone.trim(),
        customer_email: email.trim() || null,
        confirmed: true,
      })
      setCreated(result)
      setStep('done')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not submit CCTV inquiry.')
    } finally {
      setSubmitting(false)
    }
  }

  if (step === 'done' && created) {
    return (
      <section className="mx-auto max-w-xl px-4 py-12 sm:px-6">
        <Card>
          <CardHeader>
            <div className="mb-2 inline-flex size-10 items-center justify-center rounded-full bg-accent text-primary">
              <CheckCircle2 className="size-5" aria-hidden="true" />
            </div>
            <CardTitle className="text-2xl">CCTV Inquiry Confirmed</CardTitle>
            <CardDescription>
              Use your reference number and phone number to view status and accept your quotation.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-sm">
            <div className="rounded-md border border-border bg-muted/50 p-4">
              <p className="text-xs font-medium uppercase text-muted-foreground">Reference Number</p>
              <p className="mt-1 font-mono text-2xl font-bold text-foreground">
                {created.reference_no}
              </p>
              <Badge className="mt-2">{created.status}</Badge>
            </div>
            <Link
              to={`/track?ref=${encodeURIComponent(created.reference_no)}`}
              className="inline-flex h-10 items-center justify-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/90"
            >
              Track &amp; View Quotation
            </Link>
          </CardContent>
        </Card>
      </section>
    )
  }

  return (
    <section className="mx-auto max-w-2xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight text-foreground">
        Request a CCTV Quotation
      </h1>
      <p className="mt-2 text-sm text-muted-foreground">
        No login required. Submit your site requirements, review &amp; confirm, and receive a
        reference number.
      </p>

      <Card className="mt-6">
        <CardHeader>
          <CardTitle className="text-lg">
            {step === 'form' ? 'Step 1 of 2 — Site & Contact Details' : 'Step 2 of 2 — Review & Confirm'}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {error ? (
            <p role="alert" className="mb-4 rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {error}
            </p>
          ) : null}

          {step === 'form' ? (
            <form onSubmit={goToConfirm} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <label htmlFor="c-type" className="text-xs font-medium">Property Type *</label>
                  <select
                    id="c-type"
                    value={propertyType}
                    onChange={(e) => setPropertyType(e.target.value as PropertyType)}
                    className="h-9 w-full rounded-md border border-border bg-background px-2.5 text-sm"
                  >
                    <option value="HOME">Home</option>
                    <option value="SHOP">Shop</option>
                    <option value="OFFICE">Office</option>
                    <option value="WAREHOUSE">Warehouse</option>
                    <option value="OTHER">Other</option>
                  </select>
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="c-count" className="text-xs font-medium">Approx. Cameras *</label>
                  <Input id="c-count" type="number" min={1} max={200} required value={cameraCount} onChange={(e) => setCameraCount(e.target.value)} />
                </div>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="c-area" className="text-xs font-medium">City / Area *</label>
                <Input id="c-area" required value={cityArea} onChange={(e) => setCityArea(e.target.value)} />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="c-addr" className="text-xs font-medium">Site Address (private — staff only) *</label>
                <textarea
                  id="c-addr"
                  required
                  rows={2}
                  minLength={8}
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm"
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <label htmlFor="c-name" className="text-xs font-medium">Your Name *</label>
                  <Input id="c-name" required value={name} onChange={(e) => setName(e.target.value)} />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="c-phone" className="text-xs font-medium">Phone Number *</label>
                  <Input id="c-phone" required value={phone} onChange={(e) => setPhone(e.target.value)} />
                </div>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="c-email" className="text-xs font-medium">Email (optional)</label>
                <Input id="c-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="c-notes" className="text-xs font-medium">Notes (indoor/outdoor, recording days, etc.)</label>
                <textarea
                  id="c-notes"
                  rows={2}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm"
                />
              </div>

              <Button type="submit" className="w-full">
                Review &amp; Confirm
              </Button>
            </form>
          ) : (
            <div className="space-y-4 text-sm">
              <dl className="grid gap-2 rounded-md border border-border bg-muted/40 p-4 sm:grid-cols-2">
                <div><dt className="text-xs text-muted-foreground">Property</dt><dd className="font-medium">{propertyType} ({cameraCount} cameras)</dd></div>
                <div><dt className="text-xs text-muted-foreground">Area</dt><dd className="font-medium">{cityArea}</dd></div>
                <div><dt className="text-xs text-muted-foreground">Contact</dt><dd className="font-medium">{name} ({phone})</dd></div>
                <div className="sm:col-span-2"><dt className="text-xs text-muted-foreground">Site Address</dt><dd className="font-medium">{address}</dd></div>
              </dl>

              <label className="flex items-start gap-2.5">
                <input type="checkbox" className="mt-1" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
                <span>I confirm these inquiry details are accurate. A quotation is not an order until accepted.</span>
              </label>

              <div className="flex gap-3">
                <Button variant="outline" onClick={() => setStep('form')} disabled={submitting}>
                  Edit Details
                </Button>
                <Button className="flex-1" onClick={() => void handleConfirmSubmit()} disabled={submitting || !confirmed}>
                  {submitting ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : null}
                  <span>Confirm &amp; Submit Inquiry</span>
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </section>
  )
}
