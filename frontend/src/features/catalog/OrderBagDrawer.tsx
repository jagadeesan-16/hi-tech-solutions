import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  CheckCircle2,
  Loader2,
  Minus,
  Package,
  Plus,
  ShoppingCart,
  Smartphone,
  Trash2,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Sheet, SheetContent, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import {
  submitGuestOrderBatch,
  type GuestOrderBatchResponse,
} from '@/features/services/services-api'
import {
  buildGpayUpiUrl,
  buildWhatsAppUrl,
  fetchPublicSettings,
} from '@/features/settings/settings-api'
import { formatPriceINR, resolveImageUrl } from './catalog-api'
import {
  clearOrderBag,
  removeFromOrderBag,
  updateOrderBagQty,
  useOrderBag,
} from './order-bag'

export function OrderBagDrawer({
  variant = 'nav',
}: {
  variant?: 'nav' | 'mobile'
}) {
  const queryClient = useQueryClient()
  const items = useOrderBag()
  const [open, setOpen] = useState(false)
  const [step, setStep] = useState<'items' | 'form' | 'confirm' | 'done'>('items')

  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [email, setEmail] = useState('')
  const [address, setAddress] = useState('')
  const [notes, setNotes] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [idempotencyKey, setIdempotencyKey] = useState('')
  const [batchResult, setBatchResult] = useState<GuestOrderBatchResponse | null>(null)
  const [sentEmail, setSentEmail] = useState('')

  const settingsQuery = useQuery({
    queryKey: ['public-settings'],
    queryFn: ({ signal }) => fetchPublicSettings(signal),
    staleTime: 60_000,
    enabled: open,
  })

  const totalCount = items.reduce((sum, i) => sum + i.quantity, 0)
  const totalPaise = items.reduce((sum, i) => sum + i.price_paise * i.quantity, 0)

  const openDrawer = () => {
    setError(null)
    if (batchResult && items.length === 0) {
      setStep('done')
    } else {
      setStep('items')
      setBatchResult(null)
    }
    setOpen(true)
  }

  const startDetails = () => {
    setError(null)
    setConfirmed(false)
    setIdempotencyKey(crypto.randomUUID())
    setStep('form')
  }

  const goToConfirm = (e: React.FormEvent) => {
    e.preventDefault()
    if (
      name.trim().length < 2 ||
      phone.trim().length < 10 ||
      !email.trim().includes('@') ||
      address.trim().length < 8
    ) {
      setError('Please enter your name, valid phone, email address, and delivery address.')
      return
    }
    setError(null)
    setConfirmed(false)
    setIdempotencyKey(crypto.randomUUID())
    setStep('confirm')
  }

  const submitBatch = async () => {
    if (submitting) return
    if (!confirmed || items.length === 0) {
      setError('Please confirm your order before submitting.')
      return
    }
    setError(null)
    setSubmitting(true)
    try {
      const result = await submitGuestOrderBatch({
        items: items.map((i) => ({ product_id: i.product_id, quantity: i.quantity })),
        customer_name: name.trim(),
        customer_phone: phone.trim(),
        customer_email: email.trim(),
        delivery_address: address.trim(),
        notes: notes.trim() || null,
        idempotency_key: idempotencyKey || crypto.randomUUID(),
        confirmed: true,
      })
      setSentEmail(email.trim())
      setBatchResult(result)
      clearOrderBag()
      void queryClient.invalidateQueries({ queryKey: ['public-products'] })
      void queryClient.invalidateQueries({ queryKey: ['public-product'] })
      setStep('done')
    } catch (err) {
      void queryClient.invalidateQueries({ queryKey: ['public-products'] })
      void queryClient.invalidateQueries({ queryKey: ['public-product'] })
      setError(err instanceof Error ? err.message : 'Could not place order.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <>
      {variant === 'nav' ? (
        <button
          type="button"
          onClick={openDrawer}
          className="nav-link-animated inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <ShoppingCart className="size-4" aria-hidden="true" />
          <span>Cart</span>
          {totalCount > 0 ? (
            <span className="inline-flex min-w-5 items-center justify-center rounded-full bg-primary px-1.5 text-[11px] font-bold leading-5 text-primary-foreground">
              {totalCount}
            </span>
          ) : null}
        </button>
      ) : (
        <button
          type="button"
          onClick={openDrawer}
          aria-label={totalCount > 0 ? `Open Cart (${totalCount} items)` : 'Open Cart'}
          className="relative inline-flex size-9 items-center justify-center rounded-md border border-border bg-background text-foreground transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <ShoppingCart className="size-4" aria-hidden="true" />
          {totalCount > 0 ? (
            <span className="absolute -top-1.5 -right-1.5 inline-flex min-w-4 items-center justify-center rounded-full bg-primary px-1 text-[10px] font-bold leading-4 text-primary-foreground">
              {totalCount}
            </span>
          ) : null}
        </button>
      )}

      <Sheet
        open={open}
        onOpenChange={(next) => {
          setOpen(next)
          if (!next && batchResult) {
            setBatchResult(null)
          }
        }}
      >
        <SheetContent side="right" className="flex w-full flex-col overflow-y-auto sm:max-w-md">
          <SheetHeader>
            <SheetTitle>
              {step === 'done'
                ? 'Order Placed'
                : step === 'confirm'
                  ? 'Review & Confirm Order'
                  : step === 'form'
                    ? 'Order Details'
                    : `Cart (${totalCount})`}
            </SheetTitle>
          </SheetHeader>

          <div className="mt-4 flex flex-1 flex-col gap-4 px-4 pb-6">
            {error ? (
              <p role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {error}
              </p>
            ) : null}

            {step === 'items' ? (
              items.length === 0 ? (
                <div className="flex flex-1 flex-col items-center justify-center py-12 text-center text-sm text-muted-foreground">
                  <Package className="size-8" aria-hidden="true" />
                  <p className="mt-2">Your cart is empty.</p>
                  <Link
                    to="/shop"
                    onClick={() => setOpen(false)}
                    className="mt-4 inline-flex h-9 items-center rounded-md bg-primary px-4 text-xs font-medium text-primary-foreground hover:bg-primary/90"
                  >
                    Browse Products
                  </Link>
                </div>
              ) : (
                <>
                  <ul className="space-y-3">
                    {items.map((item) => (
                      <li
                        key={item.product_id}
                        className="flex items-center gap-3 rounded-lg border border-border bg-card p-2.5"
                      >
                        {item.image_url ? (
                          <img
                            src={resolveImageUrl(item.image_url)}
                            alt={item.name}
                            className="size-12 shrink-0 rounded-md object-cover"
                          />
                        ) : (
                          <div className="flex size-12 shrink-0 items-center justify-center rounded-md bg-muted text-muted-foreground">
                            <Package className="size-5" aria-hidden="true" />
                          </div>
                        )}
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-sm font-medium text-foreground">{item.name}</p>
                          <p className="text-xs text-muted-foreground">
                            {formatPriceINR(item.price_paise)} each
                          </p>
                          <div className="mt-1.5 flex items-center gap-1.5">
                            <button
                              type="button"
                              aria-label={`Decrease quantity of ${item.name}`}
                              onClick={() => updateOrderBagQty(item.product_id, item.quantity - 1)}
                              className="inline-flex size-6 items-center justify-center rounded border border-border hover:bg-muted"
                            >
                              <Minus className="size-3" aria-hidden="true" />
                            </button>
                            <span className="w-6 text-center text-xs font-semibold">
                              {item.quantity}
                            </span>
                            <button
                              type="button"
                              aria-label={`Increase quantity of ${item.name}`}
                              onClick={() => updateOrderBagQty(item.product_id, item.quantity + 1)}
                              className="inline-flex size-6 items-center justify-center rounded border border-border hover:bg-muted"
                            >
                              <Plus className="size-3" aria-hidden="true" />
                            </button>
                            <button
                              type="button"
                              aria-label={`Remove ${item.name}`}
                              onClick={() => removeFromOrderBag(item.product_id)}
                              className="ml-auto inline-flex size-6 items-center justify-center rounded text-destructive hover:bg-destructive/10"
                            >
                              <Trash2 className="size-3.5" aria-hidden="true" />
                            </button>
                          </div>
                        </div>
                      </li>
                    ))}
                  </ul>

                  <div className="mt-auto space-y-3 border-t border-border pt-4">
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-muted-foreground">Estimated Total</span>
                      <strong className="text-lg text-foreground">{formatPriceINR(totalPaise)}</strong>
                    </div>
                    <Button className="w-full" onClick={startDetails}>
                      Proceed to Order
                    </Button>
                  </div>
                </>
              )
            ) : step === 'form' ? (
              <form onSubmit={goToConfirm} className="space-y-3">
                <div className="space-y-1">
                  <label htmlFor="bag-name" className="text-xs font-medium">Full Name *</label>
                  <Input id="bag-name" required value={name} onChange={(e) => setName(e.target.value)} />
                </div>
                <div className="space-y-1">
                  <label htmlFor="bag-phone" className="text-xs font-medium">Phone *</label>
                  <Input id="bag-phone" required placeholder="10-digit mobile" value={phone} onChange={(e) => setPhone(e.target.value)} />
                </div>
                <div className="space-y-1">
                  <label htmlFor="bag-email" className="text-xs font-medium">
                    Email (for order confirmation &amp; reference numbers) *
                  </label>
                  <Input id="bag-email" type="email" required placeholder="you@example.com" value={email} onChange={(e) => setEmail(e.target.value)} />
                </div>
                <div className="space-y-1">
                  <label htmlFor="bag-addr" className="text-xs font-medium">Delivery / Pickup Address *</label>
                  <textarea
                    id="bag-addr"
                    required
                    rows={2}
                    minLength={8}
                    value={address}
                    onChange={(e) => setAddress(e.target.value)}
                    className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="bag-notes" className="text-xs font-medium">Notes (optional)</label>
                  <Input id="bag-notes" value={notes} onChange={(e) => setNotes(e.target.value)} />
                </div>
                <div className="flex gap-2 pt-2">
                  <Button type="button" variant="outline" onClick={() => setStep('items')}>
                    Back
                  </Button>
                  <Button type="submit" className="flex-1">
                    Review &amp; Confirm
                  </Button>
                </div>
              </form>
            ) : step === 'confirm' ? (
              <div className="space-y-4 text-sm">
                <div className="space-y-2 rounded-lg border border-border bg-muted/40 p-3">
                  {items.map((item) => (
                    <div key={item.product_id} className="flex justify-between gap-2 text-xs">
                      <span className="truncate">
                        {item.name} × {item.quantity}
                      </span>
                      <span className="shrink-0 font-semibold">
                        {formatPriceINR(item.price_paise * item.quantity)}
                      </span>
                    </div>
                  ))}
                  <div className="flex justify-between border-t border-border pt-2 font-bold">
                    <span>Total</span>
                    <span>{formatPriceINR(totalPaise)}</span>
                  </div>
                  <p className="pt-1 text-xs text-muted-foreground">
                    {name} • {phone} • {email}
                  </p>
                  <p className="text-xs text-muted-foreground">{address}</p>
                </div>

                <label className="flex items-start gap-2 text-xs">
                  <input
                    type="checkbox"
                    className="mt-0.5"
                    checked={confirmed}
                    onChange={(e) => setConfirmed(e.target.checked)}
                  />
                  <span>
                    I confirm this order. Final total is verified on submission. Payment is accepted
                    via <strong>Google Pay (GPay) only</strong>.
                  </span>
                </label>

                <div className="flex gap-2">
                  <Button variant="outline" onClick={() => setStep('form')} disabled={submitting}>
                    Edit
                  </Button>
                  <Button
                    className="flex-1"
                    disabled={!confirmed || submitting}
                    onClick={() => void submitBatch()}
                  >
                    {submitting ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : null}
                    <span>Confirm &amp; Place Order</span>
                  </Button>
                </div>
              </div>
            ) : batchResult ? (
              <div className="space-y-4 text-sm">
                <div className="flex items-center gap-2 text-primary">
                  <CheckCircle2 className="size-5" aria-hidden="true" />
                  <span className="font-semibold">Order Confirmed</span>
                </div>

                <div className="rounded-lg border border-border bg-muted/40 p-3 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-base font-bold text-foreground">
                      {batchResult.group_reference_no}
                    </span>
                    <Badge variant="outline">
                      {batchResult.total_quantity} item{batchResult.total_quantity === 1 ? '' : 's'}
                    </Badge>
                  </div>
                  <p className="text-base font-bold text-foreground">
                    Total: {formatPriceINR(batchResult.total_paise)}
                  </p>
                  {sentEmail ? (
                    <p className="text-xs text-muted-foreground">
                      Confirmation and reference details are being emailed to <strong>{sentEmail}</strong>.
                    </p>
                  ) : null}
                  <ul className="space-y-1.5 border-t border-border pt-2 text-xs">
                    {batchResult.orders.map((ord) => (
                      <li key={ord.reference_no} className="flex items-center justify-between gap-2">
                        <span className="truncate">
                          {ord.product_name} × {ord.quantity}
                        </span>
                        <Link
                          to={`/track?ref=${encodeURIComponent(ord.reference_no)}`}
                          onClick={() => setOpen(false)}
                          className="shrink-0 font-mono font-medium text-primary hover:underline"
                        >
                          {ord.reference_no}
                        </Link>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="space-y-2 rounded-lg border border-border bg-background p-3">
                  <div className="flex items-center gap-2 font-semibold text-foreground">
                    <Smartphone className="size-4 text-primary" aria-hidden="true" />
                    <span>Pay via Google Pay (Single Payment)</span>
                  </div>
                  {settingsQuery.data?.gpay_enabled &&
                  (settingsQuery.data.effective_gpay_number || settingsQuery.data.gpay_upi_id) ? (
                    <>
                      {settingsQuery.data.effective_gpay_number ? (
                        <p className="text-xs text-muted-foreground">
                          GPay Number:{' '}
                          <strong className="font-mono text-foreground">
                            {settingsQuery.data.effective_gpay_number}
                          </strong>
                        </p>
                      ) : null}
                      {settingsQuery.data.gpay_upi_id ? (
                        <p className="text-xs text-muted-foreground">
                          UPI ID:{' '}
                          <strong className="font-mono text-foreground">
                            {settingsQuery.data.gpay_upi_id}
                          </strong>
                        </p>
                      ) : null}
                      <p className="text-xs text-muted-foreground">
                        Send <strong>{formatPriceINR(batchResult.total_paise)}</strong> once with note{' '}
                        <code className="text-foreground">{batchResult.group_reference_no}</code>.
                      </p>
                      <div className="flex flex-wrap gap-2 pt-1">
                        {buildGpayUpiUrl({
                          upiId: settingsQuery.data.gpay_upi_id,
                          businessName: settingsQuery.data.business_name,
                          amountPaise: batchResult.total_paise,
                          orderRef: batchResult.group_reference_no,
                        }) ? (
                          <a
                            href={
                              buildGpayUpiUrl({
                                upiId: settingsQuery.data.gpay_upi_id,
                                businessName: settingsQuery.data.business_name,
                                amountPaise: batchResult.total_paise,
                                orderRef: batchResult.group_reference_no,
                              }) ?? '#'
                            }
                            className="inline-flex h-8 items-center rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground hover:bg-primary/90"
                          >
                            Open GPay / UPI App
                          </a>
                        ) : null}
                        {buildWhatsAppUrl(
                          settingsQuery.data.effective_whatsapp,
                          `Hi, I placed multi-item order ${batchResult.group_reference_no} for ${formatPriceINR(batchResult.total_paise)} and am paying via GPay.`
                        ) ? (
                          <a
                            href={
                              buildWhatsAppUrl(
                                settingsQuery.data.effective_whatsapp,
                                `Hi, I placed multi-item order ${batchResult.group_reference_no} for ${formatPriceINR(batchResult.total_paise)} and am paying via GPay.`
                              ) ?? '#'
                            }
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex h-8 items-center rounded-md border border-border px-3 text-xs font-medium text-foreground hover:bg-muted"
                          >
                            Share UTR on WhatsApp
                          </a>
                        ) : null}
                      </div>
                    </>
                  ) : (
                    <p className="text-xs text-muted-foreground">
                      Our team will confirm the GPay number before payment.
                    </p>
                  )}
                </div>

                <Button variant="outline" className="w-full" onClick={() => setOpen(false)}>
                  Done
                </Button>
              </div>
            ) : null}
          </div>
        </SheetContent>
      </Sheet>
    </>
  )
}
