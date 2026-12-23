import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, Package } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import {
  fetchPublicProduct,
  formatPriceINR,
  getAvailabilityMeta,
  resolveImageUrl,
} from './catalog-api'

export function ProductDetailPage() {
  const { slug = '' } = useParams()
  const [selectedIndex, setSelectedIndex] = useState(0)

  const productQuery = useQuery({
    queryKey: ['public-product', slug],
    queryFn: ({ signal }) => fetchPublicProduct(slug, signal),
    enabled: Boolean(slug),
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
          <div className="aspect-square overflow-hidden rounded-xl border border-border bg-muted">
            {activeImage ? (
              <img
                src={resolveImageUrl(activeImage.url)}
                alt={activeImage.alt_text ?? product.name}
                className="size-full object-cover"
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

          <div className="pt-2">
            <Link
              to="/contact"
              className="inline-flex h-10 items-center justify-center rounded-md bg-primary px-5 text-sm font-medium text-primary-foreground hover:bg-primary/90"
            >
              Inquire / Order Info
            </Link>
            <p className="mt-2 text-xs text-muted-foreground">
              Guest order placement with Review &amp; Confirm step connects in Phase 5/8.
            </p>
          </div>
        </div>
      </div>
    </section>
  )
}
