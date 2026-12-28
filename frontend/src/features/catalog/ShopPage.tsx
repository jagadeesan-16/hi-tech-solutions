import { useQuery } from '@tanstack/react-query'
import { Package, Search } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { SmoothImage } from '@/components/ui/smooth-image'
import {
  fetchPublicCategories,
  fetchPublicProducts,
  formatPriceINR,
  getAvailabilityMeta,
  resolveImageUrl,
  type ProductSort,
} from './catalog-api'

const PAGE_SIZE = 12

export function ShopPage() {
  const { slug: routeCategory } = useParams()
  const [searchInput, setSearchInput] = useState('')
  const [query, setQuery] = useState('')
  const [sort, setSort] = useState<ProductSort>('newest')
  const [offset, setOffset] = useState(0)

  const categoriesQuery = useQuery({
    queryKey: ['public-categories'],
    queryFn: ({ signal }) => fetchPublicCategories(signal),
  })

  const productsQuery = useQuery({
    queryKey: ['public-products', { query, category: routeCategory, sort, offset }],
    queryFn: ({ signal }) =>
      fetchPublicProducts(
        { q: query, category: routeCategory, sort, limit: PAGE_SIZE, offset },
        signal
      ),
  })

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    setOffset(0)
    setQuery(searchInput.trim())
  }

  const total = productsQuery.data?.total ?? 0
  const hasPrev = offset > 0
  const hasNext = offset + PAGE_SIZE < total

  return (
    <section className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-foreground">
            {routeCategory
              ? categoriesQuery.data?.find((c) => c.slug === routeCategory)?.name ?? 'Products'
              : 'Product Catalog'}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Browse accessories with up-to-date pricing and availability.
          </p>
        </div>

        <form onSubmit={handleSearch} className="flex w-full gap-2 md:max-w-sm">
          <div className="relative flex-1">
            <Search
              className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              type="search"
              placeholder="Search product, SKU, model…"
              aria-label="Search products"
              className="pl-8"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
            />
          </div>
          <Button type="submit" variant="secondary">
            Search
          </Button>
        </form>
      </div>

      <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          <Link
            to="/shop"
            onClick={() => setOffset(0)}
            className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
              !routeCategory
                ? 'border-primary bg-primary text-primary-foreground'
                : 'border-border bg-background text-muted-foreground hover:text-foreground'
            }`}
          >
            All
          </Link>
          {categoriesQuery.data?.map((cat) => (
            <Link
              key={cat.id}
              to={`/categories/${cat.slug}`}
              onClick={() => setOffset(0)}
              className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                routeCategory === cat.slug
                  ? 'border-primary bg-primary text-primary-foreground'
                  : 'border-border bg-background text-muted-foreground hover:text-foreground'
              }`}
            >
              {cat.name}
            </Link>
          ))}
        </div>

        <select
          aria-label="Sort products"
          value={sort}
          onChange={(e) => {
            setSort(e.target.value as ProductSort)
            setOffset(0)
          }}
          className="h-9 rounded-md border border-border bg-background px-3 text-xs font-medium text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <option value="newest">Newest</option>
          <option value="price_asc">Price: Low to High</option>
          <option value="price_desc">Price: High to Low</option>
          <option value="name_asc">Name: A–Z</option>
        </select>
      </div>

      {productsQuery.isLoading ? (
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 8 }).map((_, idx) => (
            <Skeleton key={idx} className="h-72 rounded-xl" />
          ))}
        </div>
      ) : productsQuery.isError ? (
        <Card className="mt-8">
          <CardContent className="py-12 text-center">
            <p className="text-sm text-destructive">
              Could not load products right now. Please try again.
            </p>
            <Button
              variant="outline"
              size="sm"
              className="mt-4"
              onClick={() => void productsQuery.refetch()}
            >
              Retry
            </Button>
          </CardContent>
        </Card>
      ) : productsQuery.data && productsQuery.data.items.length === 0 ? (
        <Card className="mt-8">
          <CardContent className="flex flex-col items-center py-14 text-center">
            <div className="flex size-12 items-center justify-center rounded-full bg-muted text-muted-foreground">
              <Package className="size-6" aria-hidden="true" />
            </div>
            <h2 className="mt-4 text-lg font-semibold text-foreground">No products published yet</h2>
            <p className="mt-1 max-w-md text-sm text-muted-foreground">
              {query
                ? `No published items matched "${query}".`
                : 'Products added and published by the admin will appear here automatically with verified pricing and availability.'}
            </p>
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {productsQuery.data?.items.map((product, index) => {
              const primaryImage = product.images[0]
              const badge = getAvailabilityMeta(product.availability)
              const isAboveFold = index < 4
              return (
                <Link
                  key={product.id}
                  to={`/shop/${product.slug}`}
                  className="group focus-visible:outline-none"
                >
                  <Card className="card-lift scroll-reveal flex h-full flex-col overflow-hidden rounded-2xl border-border/80 group-hover:border-primary/50 group-focus-visible:ring-2 group-focus-visible:ring-ring">
                    <div className="aspect-square w-full overflow-hidden bg-muted">
                      {primaryImage ? (
                        <SmoothImage
                          src={resolveImageUrl(primaryImage.url)}
                          alt={primaryImage.alt_text ?? product.name}
                          width={400}
                          height={400}
                          className="size-full object-cover transition-transform duration-300 ease-out group-hover:scale-105"
                          loading={isAboveFold ? 'eager' : 'lazy'}
                          fetchPriority={index === 0 ? 'high' : undefined}
                          decoding="async"
                        />
                      ) : (
                        <div className="flex size-full items-center justify-center text-muted-foreground">
                          <Package className="size-10" aria-hidden="true" />
                        </div>
                      )}
                    </div>
                    <CardContent className="flex flex-1 flex-col justify-between gap-3 p-4">
                      <div>
                        {product.category ? (
                          <p className="text-xs font-medium text-muted-foreground">
                            {product.category.name}
                          </p>
                        ) : null}
                        <h2 className="mt-1 line-clamp-2 text-sm font-semibold text-foreground">
                          {product.name}
                        </h2>
                        {product.compatibility ? (
                          <p className="mt-1 line-clamp-1 text-xs text-muted-foreground">
                            {product.compatibility}
                          </p>
                        ) : null}
                      </div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-base font-bold text-foreground">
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

          {total > PAGE_SIZE ? (
            <div className="mt-8 flex items-center justify-between">
              <p className="text-xs text-muted-foreground">
                Showing {offset + 1}–{Math.min(offset + PAGE_SIZE, total)} of {total}
              </p>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!hasPrev}
                  onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
                >
                  Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!hasNext}
                  onClick={() => setOffset(offset + PAGE_SIZE)}
                >
                  Next
                </Button>
              </div>
            </div>
          ) : null}
        </>
      )}
    </section>
  )
}
