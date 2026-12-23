import { Link } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'

interface InfoPageProps {
  badge: string
  title: string
  description: string
}

export function InfoPage({ badge, title, description }: InfoPageProps) {
  return (
    <section className="mx-auto max-w-3xl px-4 py-16 sm:px-6">
      <Badge variant="outline">{badge}</Badge>
      <h1 className="mt-4 text-3xl font-bold tracking-tight text-foreground">{title}</h1>
      <p className="mt-3 text-base text-muted-foreground">{description}</p>
      <div className="mt-8">
        <Link
          to="/"
          className="inline-flex h-9 items-center justify-center rounded-md border border-border px-4 text-sm font-medium text-foreground hover:bg-muted"
        >
          Back Home
        </Link>
      </div>
    </section>
  )
}

export function NotFoundPage() {
  return (
    <InfoPage
      badge="404"
      title="Page not found"
      description="The page you requested does not exist or has moved."
    />
  )
}
