import { Link, useParams } from 'react-router-dom'
import { Package } from 'lucide-react'
import { Badge } from '@/components/ui/badge'

export function CatalogPlaceholderPage() {
  const { slug } = useParams()

  return (
    <section className="mx-auto max-w-4xl px-4 py-16 sm:px-6">
      <Badge variant="outline">Phase 4 — Catalog</Badge>
      <div className="mt-6 rounded-lg border border-border bg-card p-8 text-center">
        <div className="mx-auto flex size-12 items-center justify-center rounded-full bg-muted text-muted-foreground">
          <Package className="size-6" aria-hidden="true" />
        </div>
        <h1 className="mt-4 text-2xl font-semibold text-foreground">
          {slug ? `Category: ${slug}` : 'Product Catalog'}
        </h1>
        <p className="mx-auto mt-2 max-w-md text-sm text-muted-foreground">
          Live products, compatibility details, pricing, and inventory will load directly
          from the database once the catalog backend module is connected in Phase 4.
          No demo prices or fake stock are displayed here.
        </p>
        <div className="mt-6 flex justify-center gap-3">
          <Link
            to="/services"
            className="inline-flex h-9 items-center justify-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/90"
          >
            View Services
          </Link>
          <Link
            to="/"
            className="inline-flex h-9 items-center justify-center rounded-md border border-border px-4 text-sm font-medium text-foreground hover:bg-muted"
          >
            Back Home
          </Link>
        </div>
      </div>
    </section>
  )
}
