import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, CheckCircle2, Loader2, Mail, Save } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { fetchAdminSettings, sendAdminTestEmail, updateAdminSettings } from './settings-api'

interface SettingsFormState {
  business_name: string
  phone: string
  whatsapp_number: string
  email: string
  address: string
  map_url: string
  service_area: string
  working_hours: string
  gpay_enabled: boolean
  gpay_number: string
  gpay_upi_id: string
  gpay_note: string
  about_text: string
  gst_number: string
  warranty_policy: string
  privacy_notice: string
  terms_text: string
  is_approved_for_public: boolean
}

export function AdminSettingsPage() {
  const qc = useQueryClient()
  const settingsQuery = useQuery({
    queryKey: ['admin-settings'],
    queryFn: ({ signal }) => fetchAdminSettings(signal),
    retry: false,
  })

  const [form, setForm] = useState<SettingsFormState | null>(null)
  const [feedback, setFeedback] = useState<string | null>(null)
  const [emailFeedback, setEmailFeedback] = useState<string | null>(null)

  const testEmailMut = useMutation({
    mutationFn: () => sendAdminTestEmail(),
    onSuccess: (res) =>
      setEmailFeedback(
        res.sent
          ? `Test email sent to ${res.recipient}. Check your inbox or Spam folder.`
          : 'Email could not be sent right now. Double-check your Google Apps Script setup and secret.'
      ),
    onError: (err) =>
      setEmailFeedback(err instanceof Error ? err.message : 'Could not send test email.'),
  })
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (settingsQuery.data && !form) {
      const d = settingsQuery.data
      Promise.resolve().then(() => {
        setForm({
          business_name: d.business_name,
          phone: d.phone ?? '',
          whatsapp_number: d.whatsapp_number ?? '',
          email: d.email ?? '',
          address: d.address ?? '',
          map_url: d.map_url ?? '',
          service_area: d.service_area ?? '',
          working_hours: d.working_hours,
          gpay_enabled: d.gpay_enabled,
          gpay_number: d.gpay_number ?? '',
          gpay_upi_id: d.gpay_upi_id ?? '',
          gpay_note: d.gpay_note ?? '',
          about_text: d.about_text ?? '',
          gst_number: d.gst_number ?? '',
          warranty_policy: d.warranty_policy ?? '',
          privacy_notice: d.privacy_notice ?? '',
          terms_text: d.terms_text ?? '',
          is_approved_for_public: d.is_approved_for_public,
        })
      })
    }
  }, [settingsQuery.data, form])

  const saveMut = useMutation({
    mutationFn: async () => {
      if (!form) throw new Error('Settings not loaded.')
      return updateAdminSettings({
        business_name: form.business_name.trim(),
        phone: form.phone.trim() || null,
        whatsapp_number: form.whatsapp_number.trim() || null,
        email: form.email.trim() || null,
        address: form.address.trim() || null,
        map_url: form.map_url.trim() || null,
        service_area: form.service_area.trim() || null,
        working_hours: form.working_hours.trim(),
        gpay_enabled: form.gpay_enabled,
        gpay_number: form.gpay_number.trim() || null,
        gpay_upi_id: form.gpay_upi_id.trim() || null,
        gpay_note: form.gpay_note.trim() || null,
        about_text: form.about_text.trim() || null,
        gst_number: form.gst_number.trim() || null,
        warranty_policy: form.warranty_policy.trim() || null,
        privacy_notice: form.privacy_notice.trim() || null,
        terms_text: form.terms_text.trim() || null,
        is_approved_for_public: form.is_approved_for_public,
      })
    },
    onSuccess: async () => {
      setError(null)
      setFeedback('Settings saved. Public contact, hours, and GPay info updated live.')
      await Promise.all([
        qc.invalidateQueries({ queryKey: ['admin-settings'] }),
        qc.invalidateQueries({ queryKey: ['public-settings'] }),
      ])
    },
    onError: (err) => {
      setFeedback(null)
      setError(err instanceof Error ? err.message : 'Failed to save settings.')
    },
  })

  return (
    <section className="mx-auto max-w-4xl px-4 py-12 sm:px-6">
      <Link to="/admin" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden="true" />
        Admin Console
      </Link>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <h1 className="text-3xl font-bold tracking-tight text-foreground">
          Business &amp; GPay Settings
        </h1>
        <Badge variant="outline">Admin Only</Badge>
      </div>
      <p className="mt-1 text-sm text-muted-foreground">
        Any change here updates <strong>/contact</strong>, <strong>/about</strong>, footer, WhatsApp/Call links,
        and <strong>GPay payment instructions</strong> immediately — no code changes needed.
      </p>

      {settingsQuery.isLoading || !form ? (
        <Skeleton className="mt-8 h-80 w-full rounded-xl" />
      ) : settingsQuery.isError ? (
        <p role="alert" className="mt-6 text-sm text-destructive">
          Could not load settings. Confirm your account has the ADMIN role.
        </p>
      ) : (
        <form
          className="mt-8 space-y-6"
          onSubmit={(e) => {
            e.preventDefault()
            setFeedback(null)
            setError(null)
            saveMut.mutate()
          }}
        >
          {error ? (
            <p role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {error}
            </p>
          ) : null}
          {feedback ? (
            <p className="flex items-center gap-2 rounded-md border border-primary/30 bg-accent/50 px-3 py-2 text-sm text-foreground">
              <CheckCircle2 className="size-4 text-primary" aria-hidden="true" />
              {feedback}
            </p>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Contact, Address &amp; 16-Hour Schedule</CardTitle>
              <CardDescription>
                The primary mobile number automatically powers Call, WhatsApp, and GPay unless overridden.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor="bs-name" className="text-xs font-medium">Business Name</label>
                <Input id="bs-name" required value={form.business_name} onChange={(e) => setForm({ ...form, business_name: e.target.value })} />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="bs-phone" className="text-xs font-medium">Primary Mobile Number (Call + GPay + WhatsApp)</label>
                <Input id="bs-phone" placeholder="+91 98765 43210" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="bs-wa" className="text-xs font-medium">WhatsApp Override (optional)</label>
                <Input id="bs-wa" placeholder="Defaults to Primary Mobile" value={form.whatsapp_number} onChange={(e) => setForm({ ...form, whatsapp_number: e.target.value })} />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="bs-email" className="text-xs font-medium">Email</label>
                <Input id="bs-email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <label htmlFor="bs-hours" className="text-xs font-medium">Working Hours (16 hrs daily)</label>
                <Input id="bs-hours" required placeholder="Open 16 hours daily (e.g., 7:00 AM – 11:00 PM)" value={form.working_hours} onChange={(e) => setForm({ ...form, working_hours: e.target.value })} />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <label htmlFor="bs-addr" className="text-xs font-medium">Shop Address</label>
                <textarea id="bs-addr" rows={2} value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm" />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="bs-area" className="text-xs font-medium">Service Area</label>
                <Input id="bs-area" value={form.service_area} onChange={(e) => setForm({ ...form, service_area: e.target.value })} />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="bs-map" className="text-xs font-medium">Google Maps URL (https:// only)</label>
                <Input id="bs-map" placeholder="https://maps.google.com/..." value={form.map_url} onChange={(e) => setForm({ ...form, map_url: e.target.value })} />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Payments — GPay Only</CardTitle>
              <CardDescription>
                Orders display dynamic GPay details and stay PENDING VERIFICATION until staff confirms payment receipt.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor="bs-gpay-num" className="text-xs font-medium">GPay Number Override (optional)</label>
                <Input id="bs-gpay-num" placeholder="Leave blank to use Primary Mobile" value={form.gpay_number} onChange={(e) => setForm({ ...form, gpay_number: e.target.value })} />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="bs-upi" className="text-xs font-medium">GPay UPI ID (optional)</label>
                <Input id="bs-upi" placeholder="e.g., hitech@okaxis" value={form.gpay_upi_id} onChange={(e) => setForm({ ...form, gpay_upi_id: e.target.value })} />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <label htmlFor="bs-gpay-note" className="text-xs font-medium">Payment Instructions Note</label>
                <Input id="bs-gpay-note" placeholder="Pay via Google Pay only and share your Order Reference." value={form.gpay_note} onChange={(e) => setForm({ ...form, gpay_note: e.target.value })} />
              </div>
              <label className="flex items-center gap-2 text-sm sm:col-span-2">
                <input type="checkbox" checked={form.gpay_enabled} onChange={(e) => setForm({ ...form, gpay_enabled: e.target.checked })} />
                Show GPay payment instructions on confirmed guest orders
              </label>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-lg">About, GST &amp; Policies</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <label htmlFor="bs-gst" className="text-xs font-medium">GST Number (optional)</label>
                <Input id="bs-gst" value={form.gst_number} onChange={(e) => setForm({ ...form, gst_number: e.target.value })} />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="bs-about" className="text-xs font-medium">About HI-Tech-IT-Solutions</label>
                <textarea id="bs-about" rows={3} value={form.about_text} onChange={(e) => setForm({ ...form, about_text: e.target.value })} className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm" />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="bs-warranty" className="text-xs font-medium">Warranty Policy</label>
                <textarea id="bs-warranty" rows={2} value={form.warranty_policy} onChange={(e) => setForm({ ...form, warranty_policy: e.target.value })} className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm" />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="bs-privacy" className="text-xs font-medium">Privacy Notice</label>
                <textarea id="bs-privacy" rows={3} value={form.privacy_notice} onChange={(e) => setForm({ ...form, privacy_notice: e.target.value })} className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm" />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="bs-terms" className="text-xs font-medium">Terms of Service</label>
                <textarea id="bs-terms" rows={3} value={form.terms_text} onChange={(e) => setForm({ ...form, terms_text: e.target.value })} className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm" />
              </div>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={form.is_approved_for_public} onChange={(e) => setForm({ ...form, is_approved_for_public: e.target.checked })} />
                Mark business details as approved for public release
              </label>
            </CardContent>
          </Card>

          <div className="flex justify-end">
            <Button type="submit" disabled={saveMut.isPending} className="h-10 px-6">
              {saveMut.isPending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <Save className="size-4" aria-hidden="true" />}
              <span>Save Settings</span>
            </Button>
          </div>

          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Email Notifications</CardTitle>
              <CardDescription>
                Automatic email alerts for new orders, repairs, PC builds, exchanges, and CCTV inquiries.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap items-center justify-between gap-3">
              <div className="text-sm text-muted-foreground">
                Uses your connected Gmail account (<strong>{form.email || 'set shop email above'}</strong>).
                {emailFeedback ? (
                  <p role="status" className="mt-1 text-xs font-medium text-foreground">
                    {emailFeedback}
                  </p>
                ) : null}
              </div>
              <Button
                type="button"
                variant="outline"
                disabled={testEmailMut.isPending}
                onClick={() => {
                  setEmailFeedback(null)
                  testEmailMut.mutate()
                }}
              >
                {testEmailMut.isPending ? (
                  <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                ) : (
                  <Mail className="size-4" aria-hidden="true" />
                )}
                <span>Send Test Email</span>
              </Button>
            </CardContent>
          </Card>
        </form>
      )}
    </section>
  )
}
