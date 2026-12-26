import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { formatPriceINR, rupeesToPaise } from '@/features/catalog/catalog-api'
import {
  createStaffQuotation,
  fetchStaffCctv,
  fetchStaffOrders,
  fetchStaffRepairs,
  formatStatusLabel,
  updateStaffCctvStatus,
  updateStaffOrderStatus,
  updateStaffRepairStatus,
  verifyStaffOrderPayment,
  type CctvAdminRecord,
  type GuestOrderAdminRecord,
  type PaymentStatus,
  type RepairAdminRecord,
} from './services-api'

type Tab = 'repairs' | 'cctv' | 'orders'

const REPAIR_STATUSES = [
  'SUBMITTED',
  'REVIEWING',
  'ACCEPTED',
  'SCHEDULED',
  'IN_PROGRESS',
  'WAITING_FOR_PARTS',
  'READY_FOR_PICKUP',
  'COMPLETED',
  'CANCELLED',
]

const CCTV_STATUSES = ['INQUIRY', 'REVIEWING', 'SITE_VISIT', 'QUOTED', 'ACCEPTED', 'DECLINED', 'SCHEDULED', 'COMPLETED', 'CANCELLED']
const ORDER_STATUSES = ['PENDING', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'COMPLETED', 'CANCELLED']
const PAYMENT_STATUSES: PaymentStatus[] = ['PENDING_VERIFICATION', 'VERIFIED', 'FAILED', 'REFUNDED']

export function StaffOperationsPage() {
  const qc = useQueryClient()
  const [tab, setTab] = useState<Tab>('repairs')
  const [actionError, setActionError] = useState<string | null>(null)

  const [repairTarget, setRepairTarget] = useState<RepairAdminRecord | null>(null)
  const [repairStatus, setRepairStatus] = useState('')
  const [repairNote, setRepairNote] = useState('')
  const [repairPublic, setRepairPublic] = useState(true)

  const [quoteTarget, setQuoteTarget] = useState<CctvAdminRecord | null>(null)
  const [quoteItems, setQuoteItems] = useState([{ description: '', quantity: '1', unitRupees: '' }])
  const [quoteNotes, setQuoteNotes] = useState('')

  const [paymentTarget, setPaymentTarget] = useState<GuestOrderAdminRecord | null>(null)
  const [paymentStatus, setPaymentStatus] = useState<PaymentStatus>('VERIFIED')
  const [paymentUtr, setPaymentUtr] = useState('')

  const repairsQuery = useQuery({ queryKey: ['staff-repairs'], queryFn: ({ signal }) => fetchStaffRepairs(signal) })
  const cctvQuery = useQuery({ queryKey: ['staff-cctv'], queryFn: ({ signal }) => fetchStaffCctv(signal) })
  const ordersQuery = useQuery({ queryKey: ['staff-orders'], queryFn: ({ signal }) => fetchStaffOrders(signal) })

  const invalidateAll = () =>
    Promise.all([
      qc.invalidateQueries({ queryKey: ['staff-repairs'] }),
      qc.invalidateQueries({ queryKey: ['staff-cctv'] }),
      qc.invalidateQueries({ queryKey: ['staff-orders'] }),
    ])

  const repairMut = useMutation({
    mutationFn: () => {
      if (!repairTarget) throw new Error('No repair selected.')
      return updateStaffRepairStatus(repairTarget.id, {
        status: repairStatus,
        note: repairNote.trim() || null,
        is_public: repairPublic,
      })
    },
    onSuccess: async () => {
      setActionError(null)
      setRepairTarget(null)
      setRepairNote('')
      await invalidateAll()
    },
    onError: (err) => setActionError(err instanceof Error ? err.message : 'Failed to update repair status.'),
  })

  const cctvStatusMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => updateStaffCctvStatus(id, status),
    onSuccess: () => {
      setActionError(null)
      void invalidateAll()
    },
    onError: (err) => setActionError(err instanceof Error ? err.message : 'Invalid CCTV status transition.'),
  })

  const orderStatusMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => updateStaffOrderStatus(id, status),
    onSuccess: () => {
      setActionError(null)
      void invalidateAll()
    },
    onError: (err) => setActionError(err instanceof Error ? err.message : 'Invalid order status transition.'),
  })

  const paymentMut = useMutation({
    mutationFn: () => {
      if (!paymentTarget) throw new Error('No order selected.')
      return verifyStaffOrderPayment(paymentTarget.id, {
        payment_status: paymentStatus,
        gpay_utr: paymentUtr.trim() || null,
      })
    },
    onSuccess: async () => {
      setActionError(null)
      setPaymentTarget(null)
      setPaymentUtr('')
      await invalidateAll()
    },
    onError: (err) => setActionError(err instanceof Error ? err.message : 'Failed to update GPay payment status.'),
  })

  const quoteMut = useMutation({
    mutationFn: async () => {
      if (!quoteTarget) throw new Error('No CCTV request selected.')
      const parsedItems = quoteItems.map((it) => {
        const paise = rupeesToPaise(it.unitRupees)
        const qty = Number(it.quantity)
        if (!it.description.trim() || !Number.isInteger(qty) || qty < 1 || paise === null) {
          throw new Error('Each line item needs a description, valid quantity, and INR unit price.')
        }
        return { description: it.description.trim(), quantity: qty, unit_price_paise: paise }
      })
      return createStaffQuotation(quoteTarget.id, {
        items: parsedItems,
        notes: quoteNotes.trim() || null,
      })
    },
    onSuccess: async () => {
      setActionError(null)
      setQuoteTarget(null)
      setQuoteItems([{ description: '', quantity: '1', unitRupees: '' }])
      setQuoteNotes('')
      await invalidateAll()
    },
    onError: (err) => setActionError(err instanceof Error ? err.message : 'Failed to issue quotation.'),
  })

  return (
    <section className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
      <Link to="/admin" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden="true" />
        Admin Console
      </Link>
      <h1 className="mt-2 text-3xl font-bold tracking-tight text-foreground">Operations Console</h1>
      <p className="mt-1 text-sm text-muted-foreground">
        Manage confirmed guest repair bookings, CCTV quotation requests, and product orders.
      </p>

      <div className="mt-6 flex flex-wrap gap-2">
        {(['repairs', 'cctv', 'orders'] as const).map((key) => (
          <Button
            key={key}
            variant={tab === key ? 'default' : 'outline'}
            onClick={() => {
              setTab(key)
              setActionError(null)
            }}
          >
            {key === 'repairs'
              ? `Repairs (${repairsQuery.data?.length ?? 0})`
              : key === 'cctv'
                ? `CCTV & Quotes (${cctvQuery.data?.length ?? 0})`
                : `Guest Orders (${ordersQuery.data?.length ?? 0})`}
          </Button>
        ))}
      </div>

      {actionError ? (
        <p role="alert" className="mt-4 rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {actionError}
        </p>
      ) : null}

      {tab === 'repairs' ? (
        <div className="mt-6 space-y-4">
          {repairsQuery.isLoading ? (
            <Skeleton className="h-32 w-full" />
          ) : repairsQuery.data?.length === 0 ? (
            <p className="text-sm text-muted-foreground">No repair requests yet.</p>
          ) : (
            repairsQuery.data?.map((r) => (
              <Card key={r.id}>
                <CardHeader className="pb-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <CardTitle className="font-mono text-base">{r.ticket_no}</CardTitle>
                    <div className="flex items-center gap-2">
                      <Badge>{formatStatusLabel(r.status)}</Badge>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setRepairTarget(r)
                          setRepairStatus(r.status)
                          setRepairNote('')
                          setRepairPublic(true)
                        }}
                      >
                        Update Status
                      </Button>
                    </div>
                  </div>
                  <CardDescription>
                    {formatStatusLabel(r.device_type)} — {r.brand} {r.model} • {r.customer_name} ({r.customer_phone})
                  </CardDescription>
                </CardHeader>
                <CardContent className="text-sm text-muted-foreground">{r.issue_description}</CardContent>
              </Card>
            ))
          )}
        </div>
      ) : tab === 'cctv' ? (
        <div className="mt-6 space-y-4">
          {cctvQuery.isLoading ? (
            <Skeleton className="h-32 w-full" />
          ) : cctvQuery.data?.length === 0 ? (
            <p className="text-sm text-muted-foreground">No CCTV inquiries yet.</p>
          ) : (
            cctvQuery.data?.map((c) => (
              <Card key={c.id}>
                <CardHeader className="pb-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <CardTitle className="font-mono text-base">{c.reference_no}</CardTitle>
                    <div className="flex flex-wrap items-center gap-2">
                      <select
                        aria-label={`Status for ${c.reference_no}`}
                        value={c.status}
                        onChange={(e) => cctvStatusMut.mutate({ id: c.id, status: e.target.value })}
                        className="h-8 rounded-md border border-border bg-background px-2 text-xs"
                      >
                        {CCTV_STATUSES.map((s) => (
                          <option key={s} value={s}>{formatStatusLabel(s)}</option>
                        ))}
                      </select>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setQuoteTarget(c)
                          setActionError(null)
                        }}
                      >
                        Issue Quotation
                      </Button>
                    </div>
                  </div>
                  <CardDescription>
                    {c.property_type} ({c.camera_count} cameras) • {c.customer_name} ({c.customer_phone})
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-1 text-sm text-muted-foreground">
                  <p><strong className="text-foreground">Site:</strong> {c.site_address} ({c.site_city_area})</p>
                  {c.notes ? <p>{c.notes}</p> : null}
                  {c.quotations.length > 0 ? (
                    <div className="pt-2 flex flex-wrap gap-2">
                      {c.quotations.map((q) => (
                        <Badge key={q.id} variant="outline">
                          {q.quote_no}: {formatPriceINR(q.total_paise)} ({q.status})
                        </Badge>
                      ))}
                    </div>
                  ) : null}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      ) : (
        <div className="mt-6 space-y-4">
          {ordersQuery.isLoading ? (
            <Skeleton className="h-32 w-full" />
          ) : ordersQuery.data?.length === 0 ? (
            <p className="text-sm text-muted-foreground">No guest orders yet.</p>
          ) : (
            ordersQuery.data?.map((o) => (
              <Card key={o.id}>
                <CardHeader className="pb-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <CardTitle className="font-mono text-base">{o.order_no}</CardTitle>
                      <Badge
                        variant={
                          o.payment_status === 'VERIFIED'
                            ? 'default'
                            : o.payment_status === 'FAILED'
                              ? 'destructive'
                              : 'secondary'
                        }
                      >
                        {o.payment_method} • {formatStatusLabel(o.payment_status)}
                      </Badge>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setPaymentTarget(o)
                          setPaymentStatus(
                            (PAYMENT_STATUSES.includes(o.payment_status as PaymentStatus)
                              ? o.payment_status
                              : 'VERIFIED') as PaymentStatus
                          )
                          setPaymentUtr(o.gpay_utr ?? '')
                        }}
                      >
                        Verify GPay
                      </Button>
                      <select
                        aria-label={`Status for ${o.order_no}`}
                        value={o.status}
                        onChange={(e) => orderStatusMut.mutate({ id: o.id, status: e.target.value })}
                        className="h-8 rounded-md border border-border bg-background px-2 text-xs"
                      >
                        {ORDER_STATUSES.map((s) => (
                          <option key={s} value={s}>{formatStatusLabel(s)}</option>
                        ))}
                      </select>
                    </div>
                  </div>
                  <CardDescription>
                    {o.quantity} × {o.product_name} ({o.product_sku}) = <strong>{formatPriceINR(o.total_paise)}</strong>
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-1 text-sm text-muted-foreground">
                  <p><strong className="text-foreground">{o.customer_name}</strong> ({o.customer_phone}) — {o.delivery_address}</p>
                  {o.gpay_utr ? (
                    <p>GPay UTR: <code className="text-foreground">{o.gpay_utr}</code></p>
                  ) : null}
                  {o.notes ? <p className="mt-1">Note: {o.notes}</p> : null}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {/* Repair status update dialog */}
      <Dialog open={Boolean(repairTarget)} onOpenChange={(o) => !o && setRepairTarget(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Update {repairTarget?.ticket_no}</DialogTitle>
            <DialogDescription>Choose the next status and add an update note for this repair ticket.</DialogDescription>
          </DialogHeader>
          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault()
              repairMut.mutate()
            }}
          >
            <select
              value={repairStatus}
              onChange={(e) => setRepairStatus(e.target.value)}
              className="h-9 w-full rounded-md border border-border bg-background px-2.5 text-sm"
            >
              {REPAIR_STATUSES.map((s) => (
                <option key={s} value={s}>{formatStatusLabel(s)}</option>
              ))}
            </select>
            <textarea
              rows={3}
              placeholder="Status note / technician update"
              value={repairNote}
              onChange={(e) => setRepairNote(e.target.value)}
              className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm"
            />
            <label className="flex items-center gap-2 text-xs">
              <input type="checkbox" checked={repairPublic} onChange={(e) => setRepairPublic(e.target.checked)} />
              Show note to customer on /track
            </label>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setRepairTarget(null)}>Cancel</Button>
              <Button type="submit" disabled={repairMut.isPending}>Save Update</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* CCTV Quotation dialog */}
      <Dialog open={Boolean(quoteTarget)} onOpenChange={(o) => !o && setQuoteTarget(null)}>
        <DialogContent className="max-h-[85vh] max-w-xl overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Issue Quotation for {quoteTarget?.reference_no}</DialogTitle>
            <DialogDescription>Totals are calculated automatically from the line items.</DialogDescription>
          </DialogHeader>
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault()
              quoteMut.mutate()
            }}
          >
            {quoteItems.map((it, idx) => (
              <div key={idx} className="grid grid-cols-12 gap-2">
                <Input
                  className="col-span-6"
                  placeholder="Line item (e.g., 4MP Dome Camera)"
                  value={it.description}
                  onChange={(e) => {
                    const next = [...quoteItems]
                    next[idx] = { ...it, description: e.target.value }
                    setQuoteItems(next)
                  }}
                />
                <Input
                  className="col-span-2"
                  type="number"
                  min={1}
                  placeholder="Qty"
                  value={it.quantity}
                  onChange={(e) => {
                    const next = [...quoteItems]
                    next[idx] = { ...it, quantity: e.target.value }
                    setQuoteItems(next)
                  }}
                />
                <Input
                  className="col-span-3"
                  placeholder="₹ Unit"
                  value={it.unitRupees}
                  onChange={(e) => {
                    const next = [...quoteItems]
                    next[idx] = { ...it, unitRupees: e.target.value }
                    setQuoteItems(next)
                  }}
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  disabled={quoteItems.length === 1}
                  onClick={() => setQuoteItems(quoteItems.filter((_, i) => i !== idx))}
                >
                  <Trash2 className="size-4" aria-hidden="true" />
                </Button>
              </div>
            ))}
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setQuoteItems([...quoteItems, { description: '', quantity: '1', unitRupees: '' }])}
            >
              <Plus className="size-4" aria-hidden="true" />
              Add Line Item
            </Button>
            <textarea
              rows={2}
              placeholder="Terms, installation notes, validity…"
              value={quoteNotes}
              onChange={(e) => setQuoteNotes(e.target.value)}
              className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setQuoteTarget(null)}>Cancel</Button>
              <Button type="submit" disabled={quoteMut.isPending}>Send Quotation</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* GPay Payment Verification dialog */}
      <Dialog open={Boolean(paymentTarget)} onOpenChange={(o) => !o && setPaymentTarget(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Verify GPay Payment — {paymentTarget?.order_no}</DialogTitle>
            <DialogDescription>
              Amount due: {paymentTarget ? formatPriceINR(paymentTarget.total_paise) : '—'}. Confirm against your GPay statement before marking VERIFIED. Changes are recorded in history.
            </DialogDescription>
          </DialogHeader>
          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault()
              paymentMut.mutate()
            }}
          >
            <div className="space-y-1">
              <label htmlFor="pay-status" className="text-xs font-medium">Payment Status</label>
              <select
                id="pay-status"
                value={paymentStatus}
                onChange={(e) => setPaymentStatus(e.target.value as PaymentStatus)}
                className="h-9 w-full rounded-md border border-border bg-background px-2.5 text-sm"
              >
                {PAYMENT_STATUSES.map((s) => (
                  <option key={s} value={s}>{formatStatusLabel(s)}</option>
                ))}
              </select>
            </div>
            <div className="space-y-1">
              <label htmlFor="pay-utr" className="text-xs font-medium">GPay / UPI UTR Reference (optional)</label>
              <Input
                id="pay-utr"
                maxLength={64}
                placeholder="e.g., 435812345678"
                value={paymentUtr}
                onChange={(e) => setPaymentUtr(e.target.value)}
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setPaymentTarget(null)}>Cancel</Button>
              <Button type="submit" disabled={paymentMut.isPending}>Save Payment Status</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </section>
  )
}
