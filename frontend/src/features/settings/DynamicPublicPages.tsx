import { useQuery } from '@tanstack/react-query'
import { Clock, ExternalLink, Mail, MapPin, MessageCircle, Phone, Wallet } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { buildTelUrl, buildWhatsAppUrl, fetchPublicSettings } from './settings-api'

export function ContactPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['public-settings'],
    queryFn: ({ signal }) => fetchPublicSettings(signal),
  })

  if (isLoading) {
    return (
      <section className="mx-auto max-w-4xl px-4 py-12 sm:px-6">
        <Skeleton className="h-64 rounded-xl" />
      </section>
    )
  }

  const telUrl = buildTelUrl(data?.phone)
  const waUrl = buildWhatsAppUrl(data?.effective_whatsapp, 'Hello HI-Tech-IT-Solutions, I have an inquiry.')

  return (
    <section className="mx-auto max-w-4xl px-4 py-12 sm:px-6">
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="text-3xl font-bold tracking-tight text-foreground">
          Contact {data?.business_name ?? 'HI-Tech-IT-Solutions'}
        </h1>
        <Badge variant="outline">GPay Only</Badge>
      </div>
      <p className="mt-2 text-sm text-muted-foreground">
        Call, WhatsApp, or visit our shop during working hours.
      </p>

      <div className="mt-8 grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Phone className="size-4 text-primary" aria-hidden="true" />
              Phone &amp; WhatsApp
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <p className="font-medium text-foreground">
              {data?.phone ?? 'Contact number coming soon.'}
            </p>
            <div className="flex flex-wrap gap-2">
              {telUrl ? (
                <a
                  href={telUrl}
                  className="inline-flex h-9 items-center gap-1.5 rounded-md bg-primary px-3.5 text-sm font-medium text-primary-foreground hover:bg-primary/90"
                >
                  <Phone className="size-4" aria-hidden="true" />
                  Call Now
                </a>
              ) : null}
              {waUrl ? (
                <a
                  href={waUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex h-9 items-center gap-1.5 rounded-md border border-border px-3.5 text-sm font-medium text-foreground hover:bg-muted"
                >
                  <MessageCircle className="size-4 text-primary" aria-hidden="true" />
                  WhatsApp
                </a>
              ) : null}
            </div>
            {data?.email ? (
              <p className="flex items-center gap-2 text-muted-foreground">
                <Mail className="size-4" aria-hidden="true" />
                <a href={`mailto:${data.email}`} className="hover:underline">{data.email}</a>
              </p>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Clock className="size-4 text-primary" aria-hidden="true" />
              Working Hours
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <p className="font-medium text-foreground">{data?.working_hours ?? '16 hours daily'}</p>
            {data?.service_area ? (
              <p className="text-muted-foreground">Service Area: {data.service_area}</p>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <MapPin className="size-4 text-primary" aria-hidden="true" />
              Shop Address
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <p className="whitespace-pre-line text-foreground">
              {data?.address ?? 'Shop address coming soon.'}
            </p>
            {data?.map_url ? (
              <a
                href={data.map_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline"
              >
                Open in Maps
                <ExternalLink className="size-3.5" aria-hidden="true" />
              </a>
            ) : null}
          </CardContent>
        </Card>

        <Card className="border-primary/30 bg-accent/20">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Wallet className="size-4 text-primary" aria-hidden="true" />
              Accepted Payment — GPay Only
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <p className="text-foreground">
              We accept payments <strong>exclusively via Google Pay (GPay)</strong>.
            </p>
            <p>
              GPay Number:{' '}
              <strong className="font-mono">{data?.effective_gpay_number ?? 'Shared upon order confirmation'}</strong>
            </p>
            {data?.gpay_upi_id ? (
              <p>
                UPI ID: <strong className="font-mono">{data.gpay_upi_id}</strong>
              </p>
            ) : null}
            {data?.gpay_note ? <p className="text-xs text-muted-foreground">{data.gpay_note}</p> : null}
          </CardContent>
        </Card>
      </div>
    </section>
  )
}

export function AboutPage() {
  const { data } = useQuery({
    queryKey: ['public-settings'],
    queryFn: ({ signal }) => fetchPublicSettings(signal),
  })

  return (
    <section className="mx-auto max-w-3xl px-4 py-14 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight text-foreground">
        About {data?.business_name ?? 'HI-Tech-IT-Solutions'}
      </h1>
      <p className="mt-4 whitespace-pre-line text-base leading-relaxed text-muted-foreground">
        {data?.about_text ??
          'HI-Tech-IT-Solutions offers mobile accessories, tempered glass, audio gear, mobile and laptop repairs, and CCTV installation and quotations.'}
      </p>
      <div className="mt-6 grid gap-3 text-sm sm:grid-cols-2">
        <div className="rounded-md border border-border p-4">
          <p className="text-xs font-medium uppercase text-muted-foreground">Working Hours</p>
          <p className="mt-1 font-medium text-foreground">{data?.working_hours ?? '16 hours daily'}</p>
        </div>
        <div className="rounded-md border border-border p-4">
          <p className="text-xs font-medium uppercase text-muted-foreground">Payment Method</p>
          <p className="mt-1 font-medium text-foreground">Google Pay (GPay) Only</p>
        </div>
      </div>
      {data?.gst_number ? (
        <p className="mt-4 text-xs text-muted-foreground">GSTIN: {data.gst_number}</p>
      ) : null}
    </section>
  )
}

export function PrivacyPage() {
  const { data } = useQuery({
    queryKey: ['public-settings'],
    queryFn: ({ signal }) => fetchPublicSettings(signal),
  })
  return (
    <section className="mx-auto max-w-3xl px-4 py-14 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight text-foreground">Privacy Notice</h1>
      <p className="mt-4 whitespace-pre-line text-sm leading-relaxed text-muted-foreground">
        {data?.privacy_notice ??
          'HI-Tech-IT-Solutions collects only the contact and order details needed to fulfill repair bookings, CCTV inquiries, and product orders. Please reach out via our Contact page with any privacy questions.'}
      </p>
    </section>
  )
}

export function TermsPage() {
  const { data } = useQuery({
    queryKey: ['public-settings'],
    queryFn: ({ signal }) => fetchPublicSettings(signal),
  })
  return (
    <section className="mx-auto max-w-3xl px-4 py-14 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight text-foreground">Terms of Service</h1>
      <p className="mt-4 whitespace-pre-line text-sm leading-relaxed text-muted-foreground">
        {data?.terms_text ??
          'All payments are accepted via Google Pay (GPay) only and verified by our team before order fulfillment. Repair prices and turnaround times are confirmed only after physical inspection.'}
      </p>
      {data?.warranty_policy ? (
        <div className="mt-6 rounded-md border border-border p-4">
          <h2 className="text-sm font-semibold text-foreground">Warranty Policy</h2>
          <p className="mt-1 whitespace-pre-line text-sm text-muted-foreground">{data.warranty_policy}</p>
        </div>
      ) : null}
    </section>
  )
}
