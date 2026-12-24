import { RefreshCw, Home } from 'lucide-react'
import { isRouteErrorResponse, Link, useRouteError } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'

function isChunkLoadError(error: unknown): boolean {
  if (!(error instanceof Error)) return false
  const msg = error.message.toLowerCase()
  return (
    msg.includes('failed to fetch dynamically imported module') ||
    msg.includes('loading chunk') ||
    msg.includes('importing a module script failed')
  )
}

export function RouteErrorFallback() {
  const error = useRouteError()
  const isStaleChunk = isChunkLoadError(error)
  const isNotFound = isRouteErrorResponse(error) && error.status === 404

  return (
    <section className="mx-auto flex min-h-[60vh] max-w-lg items-center justify-center px-4 py-14">
      <Card className="w-full text-center">
        <CardHeader>
          <CardTitle className="text-2xl">
            {isNotFound
              ? 'Page not found'
              : isStaleChunk
                ? 'A newer version is ready'
                : 'Something went wrong'}
          </CardTitle>
          <CardDescription>
            {isNotFound
              ? 'The page you are looking for does not exist or may have moved.'
              : isStaleChunk
                ? 'The website was just updated. Refresh to load the latest version cleanly.'
                : 'Please refresh the page or return to the homepage to continue.'}
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap justify-center gap-3">
          <Button onClick={() => window.location.reload()}>
            <RefreshCw className="size-4" aria-hidden="true" />
            <span>Refresh Page</span>
          </Button>
          <Link
            to="/"
            className="btn-modern inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-background px-3 text-sm font-medium text-foreground hover:bg-muted"
          >
            <Home className="size-4" aria-hidden="true" />
            <span>Go Home</span>
          </Link>
        </CardContent>
      </Card>
    </section>
  )
}
