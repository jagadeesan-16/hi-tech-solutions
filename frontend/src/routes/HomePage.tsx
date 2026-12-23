import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import {
  Camera,
  Headphones,
  Laptop,
  ShieldCheck,
  Smartphone,
  Wrench,
} from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  fetchPublicProducts,
  formatPriceINR,
  getAvailabilityMeta,
  resolveImageUrl,
} from '@/features/catalog/catalog-api'
import { fetchApiHealth } from '@/lib/api-client'

const OFFERINGS = [
  {
    title: 'Cases, Cables & Chargers',
    description: 'Mobile covers, cables, adapters, chargers, holders, and everyday accessories.',
    icon: Smartphone,
    to: '/shop',
  },
  {
    title: 'Audio & Tempered Glass',
    description: 'Wired earphones, compatible earbuds, and screen protection.',
    icon: Headphones,
    to: '/shop',
  },
  {
    title: 'Mobile & Laptop Repair',
    description: 'Book an inspection before any repair estimate, diagnosis, or turnaround is confirmed.',
    icon: Wrench,
    to: '/services/mobile-repair',
  },
  {
    title: 'CCTV Installation & Quotes',
    description: 'Site inquiry, review, installation scheduling, and formal quotation requests.',
    icon: Camera,
    to: '/services/cctv-installation',
  },
]

export function HomePage() {
  const healthQuery = useQuery({
    queryKey: ['api-health'],
    queryFn: ({ signal }) => fetchApiHealth(signal),
    retry: false,
  })

  const featuredQuery = useQuery({
    queryKey: ['public-products', { featured: true, limit: 4 }],
    queryFn: ({ signal }) => fetchPublicProducts({ featured: true, limit: 4 }, signal),
    retry: false,
  })

  return (
    <div>
      <section className="border-b border-border bg-secondary/40">
        <div className="mx-auto flex max-w-6xl flex-col gap-10 px-4 py-16 sm:px-6 sm:py-24 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="outline">Development Preview</Badge>
              {healthQuery.isSuccess ? (
                <Badge className="bg-primary text-primary-foreground">API Online</Badge>
              ) : healthQuery.isError ? (
                <Badge variant="secondary">API Offline</Badge>
              ) : null}
            </div>

            <h1 className="mt-5 text-3xl font-bold tracking-tight text-foreground sm:text-5xl">
              Practical tech accessories, repairs, and CCTV under one roof.
            </h1>
            <p className="mt-4 text-base text-muted-foreground sm:text-lg">
              HI-Tech Solutions serves customers across India with mobile accessories,
              laptop and smartphone servicing, and CCTV installation quotations.
              Live prices, stock, and contact details appear once approved and connected to the database.
            </p>

            <div className="mt-8 flex flex-wrap gap-3">
              <Link
                to="/shop"
                className="inline-flex h-10 items-center justify-center rounded-md bg-primary px-5 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                Shop Accessories
              </Link>
              <Link
                to="/book-service"
                className="inline-flex h-10 items-center justify-center rounded-md border border-border bg-background px-5 text-sm font-medium text-foreground transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                Book Service
              </Link>
            </div>
          </div>

          <div className="hidden shrink-0 lg:flex lg:items-center lg:justify-center">
            <img
              src="/brand/logo.png"
              alt="HI-Tech Solutions emblem"
              width={224}
              height={224}
              className="size-56 rounded-full border border-border object-cover shadow-sm"
            />
          </div>
        </div>
      </section>

      {featuredQuery.data && featuredQuery.data.items.length > 0 ? (
        <section className="mx-auto max-w-6xl px-4 pt-14 sm:px-6">
          <div className="flex items-end justify-between gap-4">
            <div>
              <h2 className="text-2xl font-semibold tracking-tight text-foreground">
                Featured Products
              </h2>
              <p className="mt-1 text-sm text-muted-foreground">
                Live pricing and availability from our catalog.
              </p>
            </div>
            <Link to="/shop" className="text-sm font-medium text-primary hover:underline">
              View all
            </Link>
          </div>
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {featuredQuery.data.items.map((product) => {
              const img = product.images[0]
              const badge = getAvailabilityMeta(product.availability)
              return (
                <Link key={product.id} to={`/shop/${product.slug}`} className="group">
                  <Card className="flex h-full flex-col overflow-hidden transition-colors group-hover:border-primary/50">
                    <div className="aspect-square bg-muted">
                      {img ? (
                        <img
                          src={resolveImageUrl(img.url)}
                          alt={img.alt_text ?? product.name}
                          className="size-full object-cover"
                          loading="lazy"
                        />
                      ) : null}
                    </div>
                    <CardContent className="flex flex-1 flex-col justify-between gap-2 p-4">
                      <p className="line-clamp-2 text-sm font-semibold text-foreground">
                        {product.name}
                      </p>
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-foreground">
                          {formatPriceINR(product.price_paise)}
                        </span>
                        <Badge variant={badge.variant}>{badge.label}</Badge>
                      </div>
                    </CardContent>
                  </Card>
                </Link>
              )
            })}
          </div>
        </section>
      ) : null}

      <section className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
        <div className="max-w-xl">
          <h2 className="text-2xl font-semibold tracking-tight text-foreground">
            Products &amp; Services
          </h2>
          <p className="mt-2 text-sm text-muted-foreground">
            Every offering follows verified inventory and inspection-first service workflows.
          </p>
        </div>

        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {OFFERINGS.map((item) => {
            const Icon = item.icon
            return (
              <Link key={item.title} to={item.to} className="group focus-visible:outline-none">
                <Card className="h-full transition-colors group-hover:border-primary/50 group-focus-visible:ring-2 group-focus-visible:ring-ring">
                  <CardHeader>
                    <div className="mb-2 inline-flex size-9 items-center justify-center rounded-md bg-accent text-accent-foreground">
                      <Icon className="size-5" aria-hidden="true" />
                    </div>
                    <CardTitle className="text-base">{item.title}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm text-muted-foreground">{item.description}</p>
                  </CardContent>
                </Card>
              </Link>
            )
          })}
        </div>
      </section>

      <section className="border-t border-border bg-muted/30">
        <div className="mx-auto grid max-w-6xl gap-6 px-4 py-12 sm:px-6 md:grid-cols-2">
          <div className="flex gap-3">
            <ShieldCheck className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden="true" />
            <div>
              <h3 className="text-sm font-semibold text-foreground">
                No fabricated prices or availability
              </h3>
              <p className="mt-1 text-sm text-muted-foreground">
                Catalog pricing and stock are served exclusively from the backend database.
                No placeholder discounts or unverified authenticity claims are displayed.
              </p>
            </div>
          </div>

          <div className="flex gap-3">
            <Laptop className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden="true" />
            <div>
              <h3 className="text-sm font-semibold text-foreground">
                Inspection-first repairs &amp; CCTV quotes
              </h3>
              <p className="mt-1 text-sm text-muted-foreground">
                Repair costs, diagnostics, and turnaround times are confirmed only after inspection.
                CCTV installations move through site review and formal quotation acceptance.
              </p>
            </div>
          </div>
        </div>
      </section>
    </div>
  )
}
