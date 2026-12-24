import { Link, useParams } from 'react-router-dom'
import { Camera, Laptop, Smartphone } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

const SERVICE_DETAILS = [
  {
    slug: 'mobile-repair',
    title: 'Mobile Repair',
    icon: Smartphone,
    description:
      'Hardware and display inspection requests for smartphones. Exact diagnosis, parts availability, pricing, and turnaround are confirmed after inspection.',
  },
  {
    slug: 'laptop-repair',
    title: 'Laptop Repair',
    icon: Laptop,
    description:
      'Inspection and servicing for laptops. Track status updates anytime using your repair ticket reference.',
  },
  {
    slug: 'cctv-installation',
    title: 'CCTV Installation & Maintenance',
    icon: Camera,
    description:
      'Inquiry, site review, installation planning, and formal quotation workflow. A quotation becomes an order only after customer acceptance.',
  },
]

export function ServicesPage() {
  const { serviceSlug } = useParams()
  const filtered = serviceSlug
    ? SERVICE_DETAILS.filter((item) => item.slug === serviceSlug)
    : SERVICE_DETAILS
  const list = filtered.length > 0 ? filtered : SERVICE_DETAILS

  return (
    <section className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
      <div className="max-w-2xl">
        <h1 className="text-3xl font-bold tracking-tight text-foreground">
          {filtered.length === 1 ? filtered[0].title : 'Repair & CCTV Services'}
        </h1>
        <p className="mt-3 text-sm text-muted-foreground sm:text-base">
          All repairs follow an inspection-first policy: no repair price, diagnosis,
          or turnaround promise is made before physical inspection.
        </p>
      </div>

      <div className="mt-8 grid gap-4 md:grid-cols-3">
        {list.map((service) => {
          const Icon = service.icon
          return (
            <Card key={service.slug} className="card-lift scroll-reveal group flex flex-col hover:border-primary/50">
              <CardHeader>
                <div className="mb-2 inline-flex size-9 items-center justify-center rounded-md bg-accent text-accent-foreground transition-transform duration-300 group-hover:scale-110 group-hover:rotate-3">
                  <Icon className="size-5" aria-hidden="true" />
                </div>
                <CardTitle>{service.title}</CardTitle>
              </CardHeader>
              <CardContent className="flex flex-1 flex-col justify-between gap-4">
                <p className="text-sm text-muted-foreground">{service.description}</p>
                <Link
                  to={
                    service.slug === 'cctv-installation'
                      ? '/request-quotation'
                      : '/book-service'
                  }
                  className="inline-flex h-9 w-fit items-center justify-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/90"
                >
                  {service.slug === 'cctv-installation'
                    ? 'Request Quotation'
                    : 'Book Inspection'}
                </Link>
              </CardContent>
            </Card>
          )
        })}
      </div>
    </section>
  )
}
