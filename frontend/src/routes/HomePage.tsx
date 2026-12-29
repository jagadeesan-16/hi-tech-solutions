import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  BadgeCheck,
  Camera,
  Cpu,
  Headphones,
  Laptop,
  Pause,
  Play,
  RefreshCw,
  ShieldCheck,
  Smartphone,
  Wrench,
} from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { SmoothImage } from '@/components/ui/smooth-image'
import {
  fetchPublicProducts,
  formatPriceINR,
  getAvailabilityMeta,
  resolveImageUrl,
} from '@/features/catalog/catalog-api'

const OFFERINGS = [
  {
    title: 'Cases, Cables & Chargers',
    description: 'Mobile covers, cables, adapters, chargers, holders, and everyday accessories.',
    icon: Smartphone,
    to: '/shop?group=accessories',
  },
  {
    title: 'Audio & Tempered Glass',
    description: 'Wired earphones, compatible earbuds, and screen protection.',
    icon: Headphones,
    to: '/shop?group=audio-glass',
  },
  {
    title: 'Mobile & Laptop Repair',
    description: 'Book an inspection before any repair estimate, diagnosis, or turnaround is confirmed.',
    icon: Wrench,
    to: '/services/mobile-repair',
  },
  {
    title: 'PC Building & Repair',
    description: 'Custom desktop PC assembly, hardware upgrades, troubleshooting, and repair.',
    icon: Cpu,
    to: '/services/pc-building',
  },
  {
    title: 'CCTV Installation & Quotes',
    description: 'Site inquiry, review, installation scheduling, and formal quotation requests.',
    icon: Camera,
    to: '/services/cctv-installation',
  },
  {
    title: 'Exchange Your Old Phone',
    description: 'Buy back your old electronic device — mobiles, laptops & desktops.',
    icon: RefreshCw,
    to: '/services/device-exchange',
  },
  {
    title: 'Refurbished / Seconds Devices',
    description: 'Pre-owned phones, laptops & desktops. Contact or visit us for current stock.',
    icon: BadgeCheck,
    to: '/services/refurbished',
  },
]

export function HomePage() {
  const [motionPaused, setMotionPaused] = useState(false)
  const featuredQuery = useQuery({
    queryKey: ['public-products', { featured: true, limit: 4 }],
    queryFn: ({ signal }) => fetchPublicProducts({ featured: true, limit: 4 }, signal),
    retry: false,
  })

  return (
    <div>
      <section className="hero-backdrop overflow-hidden border-b border-border bg-secondary/40">
        <div className="mx-auto flex max-w-6xl flex-col gap-10 px-4 py-16 sm:px-6 sm:py-24 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl">
            <div
              className="hero-stagger flex flex-wrap items-center gap-2"
              style={{ '--stagger': 0 } as React.CSSProperties}
            >
              <Badge variant="outline">Accessories • Repairs • CCTV</Badge>
            </div>

            <h1
              className="hero-stagger mt-5 text-3xl font-bold tracking-tight text-foreground sm:text-5xl"
              style={{ '--stagger': 1 } as React.CSSProperties}
            >
              Practical tech accessories, repairs, and CCTV under one roof.
            </h1>
            <p
              className="hero-stagger mt-4 text-base text-muted-foreground sm:text-lg"
              style={{ '--stagger': 2 } as React.CSSProperties}
            >
              HI-Tech-IT-Solutions offers mobile accessories, smartphone and laptop
              servicing, custom PC building and repair, and CCTV installation quotations
              — simple ordering, clear pricing, and trusted local support.
            </p>

            <div
              className="hero-stagger mt-8 flex flex-wrap gap-3"
              style={{ '--stagger': 3 } as React.CSSProperties}
            >
              <Link
                to="/shop"
                className="btn-modern btn-modern-primary inline-flex h-10 items-center justify-center rounded-md bg-primary px-5 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                Shop Accessories
              </Link>
              <Link
                to="/book-service"
                className="btn-modern inline-flex h-10 items-center justify-center rounded-md border border-border bg-background px-5 text-sm font-medium text-foreground transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                Book Service
              </Link>
            </div>

            <div
              className="hero-stagger mt-6 flex flex-wrap gap-2 text-xs text-muted-foreground"
              style={{ '--stagger': 4 } as React.CSSProperties}
            >
              <span className="inline-flex items-center gap-1.5 rounded-full border border-border/80 bg-background/80 px-3 py-1">
                <span className="size-1.5 rounded-full bg-primary" aria-hidden="true" />
                Open 16 hours daily
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-border/80 bg-background/80 px-3 py-1">
                <span className="size-1.5 rounded-full bg-primary" aria-hidden="true" />
                Inspection-first quotes
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-border/80 bg-background/80 px-3 py-1">
                <span className="size-1.5 rounded-full bg-primary" aria-hidden="true" />
                GPay Verified Orders
              </span>
            </div>
          </div>

          <div
            className="hero-stagger hidden shrink-0 flex-col items-center gap-3 lg:flex"
            style={{ '--stagger': 2 } as React.CSSProperties}
          >
            <div className="relative flex size-64 items-center justify-center">
              <div
                aria-hidden="true"
                className="hero-logo-halo absolute inset-0 rounded-full bg-primary/20 blur-2xl"
                style={{ animationPlayState: motionPaused ? 'paused' : 'running' }}
              />
              <div
                aria-hidden="true"
                className="hero-logo-orbit absolute inset-1 rounded-full border border-dashed border-primary/40"
                style={{ animationPlayState: motionPaused ? 'paused' : 'running' }}
              />
              <div
                className="hero-logo-float relative"
                style={{ animationPlayState: motionPaused ? 'paused' : 'running' }}
              >
                <span className="logo-emblem-wrap shadow-lg">
                  <img
                    src="/brand/logo.png"
                    alt="HI-Tech-IT-Solutions emblem"
                    width={224}
                    height={224}
                    className="size-56 rounded-full border border-border/80 object-cover"
                  />
                </span>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setMotionPaused((p) => !p)}
              aria-label={motionPaused ? 'Play logo animation' : 'Pause logo animation'}
              className="inline-flex items-center gap-1 rounded-full border border-border/70 bg-background/70 px-2.5 py-1 text-[11px] font-medium text-muted-foreground backdrop-blur-xs transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {motionPaused ? (
                <Play className="size-3" aria-hidden="true" />
              ) : (
                <Pause className="size-3" aria-hidden="true" />
              )}
              <span>{motionPaused ? 'Play' : 'Pause'}</span>
            </button>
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
                  <Card className="card-lift scroll-reveal flex h-full flex-col overflow-hidden rounded-2xl border-border/80 group-hover:border-primary/50">
                    <div className="aspect-square overflow-hidden bg-muted">
                      {img ? (
                        <SmoothImage
                          src={resolveImageUrl(img.url)}
                          alt={img.alt_text ?? product.name}
                          width={400}
                          height={400}
                          className="size-full object-cover transition-transform duration-300 ease-out group-hover:scale-105"
                          loading="lazy"
                          decoding="async"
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
            Quality mobile accessories, honest repair diagnostics, PC building &amp; repair, and
            professional CCTV installation.
          </p>
        </div>

        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {OFFERINGS.map((item) => {
            const Icon = item.icon
            return (
              <Link key={item.title} to={item.to} className="group focus-visible:outline-none">
                <Card className="card-lift scroll-reveal h-full rounded-2xl border-border/80 group-hover:border-primary/50 group-focus-visible:ring-2 group-focus-visible:ring-ring">
                  <CardHeader>
                    <div className="mb-2 inline-flex size-9 items-center justify-center rounded-md bg-accent text-accent-foreground transition-transform duration-300 group-hover:scale-110 group-hover:rotate-3">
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
                Transparent pricing &amp; live availability
              </h3>
              <p className="mt-1 text-sm text-muted-foreground">
                Every product displays up-to-date pricing and stock status with clear GPay-only
                payment verification and no hidden charges.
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
