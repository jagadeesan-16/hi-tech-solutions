import { CheckCircle2, Loader2 } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { formatStatusLabel, submitGuestRepair, type DeviceType, type RepairPublicSummary } from './services-api'
import { saveRecentReference } from './recent-refs'

const VALID_DEVICE_TYPES: ReadonlySet<DeviceType> = new Set([
  'MOBILE',
  'LAPTOP',
  'DESKTOP_PC',
  'PC_BUILD',
  'EXCHANGE',
])

export function BookRepairPage() {
  const [searchParams] = useSearchParams()
  const requestedType = searchParams.get('type') as DeviceType | null
  const initialDeviceType: DeviceType =
    requestedType && VALID_DEVICE_TYPES.has(requestedType) ? requestedType : 'MOBILE'

  const [step, setStep] = useState<'form' | 'confirm' | 'done'>('form')
  const [deviceType, setDeviceType] = useState<DeviceType>(initialDeviceType)
  const [brand, setBrand] = useState('')
  const [model, setModel] = useState('')
  const [issue, setIssue] = useState('')
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [email, setEmail] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [created, setCreated] = useState<RepairPublicSummary | null>(null)

  const goToConfirm = (e: React.FormEvent) => {
    e.preventDefault()
    if (!brand.trim() || !model.trim() || issue.trim().length < 10 || name.trim().length < 2 || phone.trim().length < 10) {
      setError('Please complete all required fields (issue at least 10 characters, valid phone).')
      return
    }
    setError(null)
    setConfirmed(false)
    setStep('confirm')
  }

  const handleConfirmSubmit = async () => {
    if (!confirmed) {
      setError('Please confirm your repair request details before submitting.')
      return
    }
    setError(null)
    setSubmitting(true)
    try {
      const result = await submitGuestRepair({
        device_type: deviceType,
        brand: brand.trim(),
        model: model.trim(),
        issue_description: issue.trim(),
        customer_name: name.trim(),
        customer_phone: phone.trim(),
        customer_email: email.trim() || null,
        confirmed: true,
      })
      saveRecentReference({
        ref: result.reference_no,
        kind: 'repair',
        label: `${brand.trim()} ${model.trim()}`,
      })
      setCreated(result)
      setStep('done')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not submit repair request.')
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
            <CardTitle className="text-2xl">Repair Request Confirmed</CardTitle>
            <CardDescription>
              Save your ticket number and phone number to check status anytime — no account needed.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-sm">
            <div className="rounded-md border border-border bg-muted/50 p-4">
              <p className="text-xs font-medium uppercase text-muted-foreground">Ticket Reference</p>
              <p className="mt-1 font-mono text-2xl font-bold text-foreground">
                {created.reference_no}
              </p>
              <Badge className="mt-2">{created.status}</Badge>
            </div>
            <p className="text-muted-foreground">
              Inspection-first policy: no repair price, diagnosis, or turnaround time is finalized
              until physical inspection.
            </p>
            <div className="flex flex-wrap gap-3">
              <Link
                to={`/track?ref=${encodeURIComponent(created.reference_no)}`}
                className="inline-flex h-10 items-center justify-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/90"
              >
                Track Status
              </Link>
              <Link
                to="/"
                className="inline-flex h-10 items-center justify-center rounded-md border border-border px-4 text-sm font-medium text-foreground hover:bg-muted"
              >
                Back Home
              </Link>
            </div>
          </CardContent>
        </Card>
      </section>
    )
  }

  const isPcBuild = deviceType === 'PC_BUILD'
  const isExchange = deviceType === 'EXCHANGE'

  return (
    <section className="mx-auto max-w-2xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight text-foreground">
        {isPcBuild
          ? 'Book PC Building Service'
          : isExchange
            ? 'Exchange / Buy Back Your Old Device'
            : 'Book a Repair'}
      </h1>
      <p className="mt-2 text-sm text-muted-foreground">
        {isPcBuild
          ? 'Share your custom desktop PC requirements or upgrade needs. Review and confirm your details before submitting — final quote and build timeline are confirmed after review.'
          : isExchange
            ? 'Sell or exchange your old mobile, laptop, or desktop PC. Review and confirm your details — final exchange or buyback value is confirmed only after physical inspection.'
            : 'No login required. Review and confirm your details before submitting. No repair price or turnaround is promised before inspection.'}
      </p>

      <Card className="mt-6">
        <CardHeader>
          <CardTitle className="text-lg">
            {step === 'form' ? 'Step 1 of 2 — Device & Contact Details' : 'Step 2 of 2 — Review & Confirm'}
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
                  <label htmlFor="r-type" className="text-xs font-medium">Device Type *</label>
                  <select
                    id="r-type"
                    value={deviceType}
                    onChange={(e) => setDeviceType(e.target.value as DeviceType)}
                    className="h-9 w-full rounded-md border border-border bg-background px-2.5 text-sm"
                  >
                    <option value="MOBILE">Mobile Phone</option>
                    <option value="LAPTOP">Laptop</option>
                    <option value="DESKTOP_PC">Desktop PC Repair</option>
                    <option value="PC_BUILD">PC Building Service</option>
                    <option value="EXCHANGE">Exchange / Buy Back (Mobile, Laptop, Desktop)</option>
                  </select>
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="r-brand" className="text-xs font-medium">
                    {isPcBuild ? 'Preferred Platform / Brand *' : 'Brand *'}
                  </label>
                  <Input
                    id="r-brand"
                    required
                    placeholder={isPcBuild ? 'Intel, AMD, Custom Build…' : 'Samsung, HP, Dell…'}
                    value={brand}
                    onChange={(e) => setBrand(e.target.value)}
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="r-model" className="text-xs font-medium">
                  {isPcBuild
                    ? 'Build Purpose / Type *'
                    : isExchange
                      ? 'Device Type, Model & Storage *'
                      : 'Model *'}
                </label>
                <Input
                  id="r-model"
                  required
                  placeholder={
                    isPcBuild
                      ? 'e.g., Office PC, Gaming PC, Editing Workstation'
                      : isExchange
                        ? 'e.g., Mobile iPhone 13 128GB / Laptop Dell i5'
                        : 'e.g., Galaxy A55 / Pavilion 15'
                  }
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="r-issue" className="text-xs font-medium">
                  {isPcBuild
                    ? 'Requirements / Specs Needed *'
                    : isExchange
                      ? 'Condition & Accessories Included *'
                      : 'Issue Description *'}
                </label>
                <textarea
                  id="r-issue"
                  required
                  rows={3}
                  minLength={10}
                  placeholder={
                    isPcBuild
                      ? 'Share budget range, preferred parts, software needs, or upgrade details (at least 10 characters)'
                      : isExchange
                        ? 'Mention working condition, battery/screen health, age, box/charger, or if exchanging for another device (at least 10 characters)'
                        : 'Describe the problem clearly (at least 10 characters)'
                  }
                  value={issue}
                  onChange={(e) => setIssue(e.target.value)}
                  className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <label htmlFor="r-name" className="text-xs font-medium">Your Name *</label>
                  <Input id="r-name" required value={name} onChange={(e) => setName(e.target.value)} />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="r-phone" className="text-xs font-medium">Phone Number *</label>
                  <Input id="r-phone" required placeholder="10-digit mobile number" value={phone} onChange={(e) => setPhone(e.target.value)} />
                </div>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="r-email" className="text-xs font-medium">
                  Email (optional — to receive your reference number)
                </label>
                <Input id="r-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
              </div>

              <Button type="submit" className="w-full">
                Review &amp; Confirm
              </Button>
            </form>
          ) : (
            <div className="space-y-4 text-sm">
              <dl className="grid gap-2 rounded-md border border-border bg-muted/40 p-4 sm:grid-cols-2">
                <div><dt className="text-xs text-muted-foreground">Service / Device</dt><dd className="font-medium">{formatStatusLabel(deviceType)} — {brand} {model}</dd></div>
                <div><dt className="text-xs text-muted-foreground">Customer</dt><dd className="font-medium">{name} ({phone})</dd></div>
                <div className="sm:col-span-2"><dt className="text-xs text-muted-foreground">{isPcBuild ? 'Requirements' : 'Issue'}</dt><dd className="font-medium">{issue}</dd></div>
              </dl>

              <label className="flex items-start gap-2.5 text-sm">
                <input type="checkbox" className="mt-1" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
                <span>
                  I confirm these details are accurate and understand that final repair cost and
                  turnaround are confirmed only after inspection.
                </span>
              </label>

              <div className="flex gap-3">
                <Button variant="outline" onClick={() => setStep('form')} disabled={submitting}>
                  Edit Details
                </Button>
                <Button className="flex-1" onClick={() => void handleConfirmSubmit()} disabled={submitting || !confirmed}>
                  {submitting ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : null}
                  <span>Confirm &amp; Submit Repair</span>
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </section>
  )
}
