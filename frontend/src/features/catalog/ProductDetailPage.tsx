import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Check, CheckCircle2, Loader2, Package, ShoppingCart, Smartphone } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { SmoothImage } from '@/components/ui/smooth-image'
import {
  formatStatusLabel,
  submitGuestOrder,
  type GuestOrderPublicSummary,
} from '@/features/services/services-api'
import {
  buildGpayUpiUrl,
  buildWhatsAppUrl,
  fetchPublicSettings,
} from '@/features/settings/settings-api'
import {
  fetchPublicProduct,
  formatPriceINR,
  getAvailabilityMeta,
  resolveImageUrl,
} from './catalog-api'
import { addToOrderBag } from './order-bag'

export function ProductDetailPage() {
  const queryClient = useQueryClient()
  const { slug = '' } = useParams()
  const [selectedIndex, setSelectedIndex] = useState(0)

  const [orderStep, setOrderStep] = useState<'idle' | 'form' | 'confirm' | 'done'>('idle')
  const [qty, setQty] = useState('1')
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [email, setEmail] = useState('')
  const [address, setAddress] = useState('')
  const [notes, setNotes] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [orderError, setOrderError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [createdOrder, setCreatedOrder] = useState<GuestOrderPublicSummary | null>(null)
  const [idempotencyKey, setIdempotencyKey] = useState('')
  const [addedToBag, setAddedToBag] = useState(false)

  const productQuery = useQuery({
    queryKey: ['public-product', slug],
    queryFn: ({ signal }) => fetchPublicProduct(slug, signal),
    enabled: Boolean(slug),
  })

  const settingsQuery = useQuery({
    queryKey: ['public-settings'],
    queryFn: ({ signal }) => fetchPublicSettings(signal),
    staleTime: 60_000,
  })

  if (productQuery.isLoading) {
    return (
      <section className="mx-auto max-w-5xl px-4 py-12 sm:px-6">
        <Skeleton className="h-96 rounded-xl" />
      </section>
    )
  }

  if (productQuery.isError || !productQuery.data) {
    return (
      <section className="mx-auto max-w-3xl px-4 py-16 text-center sm:px-6">
        <h1 className="text-2xl font-semibold text-foreground">Product not found</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          This product may have been archived or is not published yet.
        </p>
        <Link
          to="/shop"
          className="mt-6 inline-flex h-9 items-center gap-2 rounded-md border border-border px-4 text-sm font-medium text-foreground hover:bg-muted"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          Back to catalog
        </Link>
      </section>
    )
  }

  const product = productQuery.data
  const badge = getAvailabilityMeta(product.availability)
  const activeImage = product.images[selectedIndex] ?? product.images[0]
  const canOrder = product.availability !== 'out_of_stock'
  const parsedQty = Math.max(1, Number.parseInt(qty, 10) || 1)
  const estimatedTotalPaise = product.price_paise * parsedQty

  const startOrder = () => {
    setOrderError(null)
    setConfirmed(false)
    setIdempotencyKey(crypto.randomUUID())
    setOrderStep('form')
  }

  const goToConfirm = (e: React.FormEvent) => {
    e.preventDefault()
    if (
      parsedQty < 1 ||
      parsedQty > 50 ||
      name.trim().length < 2 ||
      phone.trim().length < 10 ||
      !email.trim().includes('@') ||
      address.trim().length < 8
    ) {
      setOrderError('Please complete quantity, name, valid phone, email address, and delivery address.')
      return
    }
    setOrderError(null)
    setConfirmed(false)
    setIdempotencyKey(crypto.randomUUID())
    setOrderStep('confirm')
  }

  const confirmAndPlaceOrder = async () => {
    if (submitting) return
    if (!confirmed) {
      setOrderError('Please confirm your order before submitting.')
      return
    }
    setOrderError(null)
    setSubmitting(true)
    try {
      const result = await submitGuestOrder({
        product_id: product.id,
        quantity: parsedQty,
        customer_name: name.trim(),
        customer_phone: phone.trim(),
        customer_email: email.trim(),
        delivery_address: address.trim(),
        notes: notes.trim() || null,
        idempotency_key: idempotencyKey || crypto.randomUUID(),
        confirmed: true,
      })
      setCreatedOrder(result)
      setOrderStep('done')
      void queryClient.invalidateQueries({ queryKey: ['public-products'] })
      void productQuery.refetch()
    } catch (err) {
      void queryClient.invalidateQueries({ queryKey: ['public-products'] })
      void productQuery.refetch()
      setOrderError(err instanceof Error ? err.message : 'Could not place order.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="mx-auto max-w-5xl px-4 py-12 sm:px-6">
      <Link
        to="/shop"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden="true" />
        Back to Shop
      </Link>

      <div className="mt-6 grid gap-8 md:grid-cols-2">
        <div className="space-y-3">
          <div className="aspect-square overflow-hidden rounded-2xl border border-border bg-muted shadow-xs">
            {activeImage ? (
              <SmoothImage
                src={resolveImageUrl(activeImage.url)}
                alt={activeImage.alt_text ?? product.name}
                width={640}
                height={640}
                loading="eager"
                fetchPriority="high"
                decoding="async"
                className="size-full object-cover"
                fallbackIconClassName="size-16"
              />
            ) : (
              <div className="flex size-full items-center justify-center text-muted-foreground">
                <Package className="size-16" aria-hidden="true" />
              </div>
            )}
          </div>
          {product.images.length > 1 ? (
            <div className="flex gap-2 overflow-x-auto pb-1">
              {product.images.map((img, idx) => (
                <button
                  key={img.id}
                  type="button"
                  onClick={() => setSelectedIndex(idx)}
                  className={`size-16 shrink-0 overflow-hidden rounded-md border ${
                    idx === selectedIndex ? 'border-primary ring-2 ring-primary/30' : 'border-border'
                  }`}
                >
                  <img
                    src={resolveImageUrl(img.url)}
                    alt={img.alt_text ?? product.name}
                    width={64}
                    height={64}
                    loading="lazy"
                    decoding="async"
                    className="size-full object-cover"
                  />
                </button>
              ))}
            </div>
          ) : null}
        </div>

        <div className="space-y-5">
          <div>
            {product.category ? (
              <p className="text-xs font-semibold uppercase tracking-wide text-primary">
                {product.category.name}
              </p>
            ) : null}
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-foreground">
              {product.name}
            </h1>
            <p className="mt-1 text-xs text-muted-foreground">SKU: {product.sku}</p>
          </div>

          <div className="flex items-center gap-3">
            <span className="text-3xl font-bold text-foreground">
              {formatPriceINR(product.price_paise)}
            </span>
            <Badge variant={badge.variant}>{badge.label}</Badge>
          </div>

          {product.compatibility ? (
            <Card>
              <CardContent className="p-4 text-sm">
                <p className="text-xs font-semibold uppercase text-muted-foreground">Compatibility</p>
                <p className="mt-1 text-foreground">{product.compatibility}</p>
              </CardContent>
            </Card>
          ) : null}

          {product.description ? (
            <div className="space-y-1 text-sm leading-relaxed text-muted-foreground">
              <p className="text-xs font-semibold uppercase text-foreground">Description</p>
              <p className="whitespace-pre-line">{product.description}</p>
            </div>
          ) : null}

          {orderStep === 'idle' ? (
            <div className="pt-2">
              <div className="flex flex-wrap gap-2">
                <Button disabled={!canOrder} onClick={startOrder} className="h-10 px-6">
                  {canOrder ? 'Order Now' : 'Out of Stock'}
                </Button>
                {canOrder ? (
                  <Button
                    type="button"
                    variant="outline"
                    className="h-10 px-5"
                    onClick={() => {
                      addToOrderBag({
                        product_id: product.id,
                        name: product.name,
                        sku: product.sku,
                        price_paise: product.price_paise,
                        image_url: product.images[0]?.url ?? null,
                      })
                      setAddedToBag(true)
                      window.setTimeout(() => setAddedToBag(false), 1500)
                    }}
                  >
                    {addedToBag ? (
                      <Check className="size-4" aria-hidden="true" />
                    ) : (
                      <ShoppingCart className="size-4" aria-hidden="true" />
                    )}
                    <span>{addedToBag ? 'Added to Cart' : 'Add to Cart'}</span>
                  </Button>
                ) : null}
              </div>
              <p className="mt-2 text-xs text-muted-foreground">
                Order this item now or add multiple products to buy them together with one GPay payment.
              </p>
            </div>
          ) : orderStep === 'done' && createdOrder ? (
            <Card className="border-primary/40 bg-accent/30">
              <CardHeader>
                <div className="mb-1 inline-flex size-9 items-center justify-center rounded-full bg-accent text-primary">
                  <CheckCircle2 className="size-5" aria-hidden="true" />
                </div>
                <CardTitle>Order Request Confirmed</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="font-mono text-xl font-bold text-foreground">
                    {createdOrder.reference_no}
                  </p>
                  <Badge variant="outline">
                    {createdOrder.payment_method} • {formatStatusLabel(createdOrder.payment_status)}
                  </Badge>
                </div>
                <p className="text-muted-foreground">
                  {createdOrder.quantity} × {createdOrder.product_name} ={' '}
                  <strong className="text-foreground">{formatPriceINR(createdOrder.total_paise)}</strong>
                </p>
                {email.trim() ? (
                  <p className="text-xs text-muted-foreground">
                    Order confirmation and reference number <strong className="text-foreground">{createdOrder.reference_no}</strong> are being emailed to{' '}
                    <strong className="text-foreground">{email.trim()}</strong>.
                  </p>
                ) : null}

                <div className="space-y-2 rounded-lg border border-border bg-background p-4">
                  <div className="flex items-center gap-2 font-semibold text-foreground">
                    <Smartphone className="size-4 text-primary" aria-hidden="true" />
                    <span>Pay via Google Pay (GPay Only)</span>
                  </div>
                  {settingsQuery.data?.gpay_enabled &&
                  (settingsQuery.data.effective_gpay_number || settingsQuery.data.gpay_upi_id) ? (
                    <>
                      {settingsQuery.data.effective_gpay_number ? (
                        <p className="text-muted-foreground">
                          GPay Mobile Number:{' '}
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
                        Send exactly <strong>{formatPriceINR(createdOrder.total_paise)}</strong> and mention{' '}
                        <code className="text-foreground">{createdOrder.reference_no}</code> in the note.
                        Staff will verify your payment manually before dispatch.
                      </p>
                      {settingsQuery.data.gpay_note ? (
                        <p className="text-xs text-muted-foreground">{settingsQuery.data.gpay_note}</p>
                      ) : null}
                      <div className="flex flex-wrap gap-2 pt-1">
                        {buildGpayUpiUrl({
                          upiId: settingsQuery.data.gpay_upi_id,
                          businessName: settingsQuery.data.business_name,
                          amountPaise: createdOrder.total_paise,
                          orderRef: createdOrder.reference_no,
                        }) ? (
                          <a
                            href={
                              buildGpayUpiUrl({
                                upiId: settingsQuery.data.gpay_upi_id,
                                businessName: settingsQuery.data.business_name,
                                amountPaise: createdOrder.total_paise,
                                orderRef: createdOrder.reference_no,
                              }) ?? '#'
                            }
                            className="inline-flex h-8 items-center rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground hover:bg-primary/90"
                          >
                            Open GPay / UPI App
                          </a>
                        ) : null}
                        {buildWhatsAppUrl(
                          settingsQuery.data.effective_whatsapp,
                          `Hi, I placed order ${createdOrder.reference_no} for ${formatPriceINR(createdOrder.total_paise)} and am paying via GPay.`
                        ) ? (
                          <a
                            href={
                              buildWhatsAppUrl(
                                settingsQuery.data.effective_whatsapp,
                                `Hi, I placed order ${createdOrder.reference_no} for ${formatPriceINR(createdOrder.total_paise)} and am paying via GPay.`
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

                <Link
                  to={`/track?ref=${encodeURIComponent(createdOrder.reference_no)}`}
                  className="inline-flex h-9 items-center justify-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/90"
                >
                  Track Order
                </Link>
              </CardContent>
            </Card>
          ) : (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  {orderStep === 'form' ? 'Step 1 of 2 — Order Details' : 'Step 2 of 2 — Review & Confirm Order'}
                </CardTitle>
              </CardHeader>
              <CardContent>
                {orderError ? (
                  <p role="alert" className="mb-3 rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
                    {orderError}
                  </p>
                ) : null}

                {orderStep === 'form' ? (
                  <form onSubmit={goToConfirm} className="space-y-3">
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div className="space-y-1">
                        <label htmlFor="o-qty" className="text-xs font-medium">Quantity *</label>
                        <Input id="o-qty" type="number" min={1} max={50} required value={qty} onChange={(e) => setQty(e.target.value)} />
                      </div>
                      <div className="space-y-1">
                        <label htmlFor="o-phone" className="text-xs font-medium">Phone *</label>
                        <Input id="o-phone" required placeholder="10-digit mobile" value={phone} onChange={(e) => setPhone(e.target.value)} />
                      </div>
                    </div>
                    <div className="space-y-1">
                      <label htmlFor="o-name" className="text-xs font-medium">Full Name *</label>
                      <Input id="o-name" required value={name} onChange={(e) => setName(e.target.value)} />
                    </div>
                    <div className="space-y-1">
                      <label htmlFor="o-email" className="text-xs font-medium">
                        Email (for order confirmation &amp; reference number) *
                      </label>
                      <Input
                        id="o-email"
                        type="email"
                        required
                        placeholder="you@example.com"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                      />
                    </div>
                    <div className="space-y-1">
                      <label htmlFor="o-addr" className="text-xs font-medium">Delivery / Pickup Address *</label>
                      <textarea
                        id="o-addr"
                        required
                        rows={2}
                        minLength={8}
                        value={address}
                        onChange={(e) => setAddress(e.target.value)}
                        className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm"
                      />
                    </div>
                    <div className="space-y-1">
                      <label htmlFor="o-notes" className="text-xs font-medium">Notes (optional)</label>
                      <Input id="o-notes" value={notes} onChange={(e) => setNotes(e.target.value)} />
                    </div>
                    <div className="flex gap-2 pt-1">
                      <Button type="button" variant="outline" onClick={() => setOrderStep('idle')}>Cancel</Button>
                      <Button type="submit" className="flex-1">Review &amp; Confirm</Button>
                    </div>
                  </form>
                ) : (
                  <div className="space-y-3 text-sm">
                    <div className="rounded-md border border-border bg-muted/40 p-3 space-y-1">
                      <p><strong>{product.name}</strong> × {parsedQty}</p>
                      <p className="text-base font-bold text-foreground">
                        Total: {formatPriceINR(estimatedTotalPaise)}
                      </p>
                      <p className="text-xs text-muted-foreground">{name} • {phone}</p>
                      <p className="text-xs text-muted-foreground">{address}</p>
                    </div>
                    <label className="flex items-start gap-2 text-xs">
                      <input type="checkbox" className="mt-0.5" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
                      <span>
                        I confirm this order request. Final total is confirmed on submission. Payment is accepted via <strong>Google Pay (GPay) only</strong> and verified by our team.
                      </span>
                    </label>
                    <div className="flex gap-2">
                      <Button variant="outline" onClick={() => setOrderStep('form')} disabled={submitting}>Edit</Button>
                      <Button className="flex-1" disabled={!confirmed || submitting} onClick={() => void confirmAndPlaceOrder()}>
                        {submitting ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : null}
                        <span>Confirm &amp; Place Order</span>
                      </Button>
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </section>
  )
}
