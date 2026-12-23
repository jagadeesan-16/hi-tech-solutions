import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, Bot, Camera, Clock, LogOut, Package, Settings, ShieldCheck, Users, Wrench } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { ApiError, apiRequest } from '@/lib/api-client'
import { useAuth } from './auth-context'

interface AuthMeResponse {
  id: string
  email: string
  full_name: string | null
  roles: Array<'ADMIN' | 'STAFF'>
  is_active: boolean
  aal: string | null
}

const MODULES = [
  {
    title: 'Products & Images',
    description: 'Create/edit products, pricing, SKU, visibility, stock adjustments, and upload product photos.',
    icon: Package,
    adminOnly: true,
    to: '/admin/products',
  },
  {
    title: 'Repairs & Orders',
    description: 'Review confirmed guest orders, repair bookings, status updates, and technician notes.',
    icon: Wrench,
    adminOnly: false,
    to: '/admin/operations',
  },
  {
    title: 'CCTV & Quotations',
    description: 'Review site inquiries, issue formal quotations, and track approvals.',
    icon: Camera,
    adminOnly: false,
    to: '/admin/operations',
  },
  {
    title: 'Internal Assistant',
    description: 'Live DB reports, low-stock alerts, product search, and upload/operations guides (no external API).',
    icon: Bot,
    adminOnly: true,
    to: '/admin/assistant',
  },
  {
    title: 'Business & GPay Settings',
    description: 'Update mobile number, address, 16-hr schedule, GPay UPI details, and public policies dynamically.',
    icon: Settings,
    adminOnly: true,
    to: '/admin/settings',
  },
  {
    title: 'Users & Audit Logs',
    description: 'Grant or revoke ADMIN/STAFF roles and inspect the immutable security audit trail.',
    icon: Users,
    adminOnly: true,
    to: '/admin/users',
  },
]

export function AdminDashboardPage() {
  const { user, signOut, idleTimeoutMinutes } = useAuth()
  const navigate = useNavigate()
  const [signingOut, setSigningOut] = useState(false)

  const meQuery = useQuery({
    queryKey: ['auth-me', user?.id],
    queryFn: ({ signal }) => apiRequest<AuthMeResponse>('/auth/me', { authenticated: true, signal }),
    enabled: Boolean(user),
    retry: false,
  })

  // Auto-expire session if backend rejects the access token with 401.
  useEffect(() => {
    if (meQuery.error instanceof ApiError && meQuery.error.kind === 'unauthorized') {
      void signOut('expired').then(() => {
        navigate('/admin/login?reason=session_expired', { replace: true })
      })
    }
  }, [meQuery.error, navigate, signOut])

  const handleSignOut = async () => {
    setSigningOut(true)
    await signOut('manual')
    navigate('/admin/login', { replace: true })
  }

  const isForbidden = meQuery.error instanceof ApiError && meQuery.error.kind === 'forbidden'
  const isOtherError =
    meQuery.isError &&
    !isForbidden &&
    !(meQuery.error instanceof ApiError && meQuery.error.kind === 'unauthorized')

  return (
    <section className="mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            {meQuery.data ? (
              meQuery.data.roles.map((role) => (
                <Badge key={role}>{role}</Badge>
              ))
            ) : (
              <Badge variant="outline">Verifying Role</Badge>
            )}
            <Badge variant="outline" className="gap-1">
              <Clock className="size-3" aria-hidden="true" />
              <span>{idleTimeoutMinutes}m idle timeout</span>
            </Badge>
          </div>
          <h1 className="mt-3 text-3xl font-bold tracking-tight text-foreground">
            Admin Console
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Signed in as{' '}
            <span className="font-medium text-foreground">
              {meQuery.data?.email ?? user?.email ?? '—'}
            </span>
          </p>
        </div>

        <Button variant="outline" onClick={handleSignOut} disabled={signingOut}>
          <LogOut className="size-4" aria-hidden="true" />
          <span>Sign out</span>
        </Button>
      </div>

      {meQuery.isLoading ? (
        <div className="mt-8 grid gap-4 md:grid-cols-3">
          <Skeleton className="h-36 rounded-xl" />
          <Skeleton className="h-36 rounded-xl" />
          <Skeleton className="h-36 rounded-xl" />
        </div>
      ) : isForbidden ? (
        <Card className="mt-8 border-destructive/40 bg-destructive/5">
          <CardHeader>
            <div className="mb-1 inline-flex size-9 items-center justify-center rounded-md bg-destructive/15 text-destructive">
              <AlertTriangle className="size-5" aria-hidden="true" />
            </div>
            <CardTitle>Not authorized yet</CardTitle>
            <CardDescription>
              Your Supabase Auth session is valid, but FastAPI denied access because this account is
              not mapped to an active <code className="text-foreground">ADMIN</code> or{' '}
              <code className="text-foreground">STAFF</code> role in PostgreSQL.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm text-muted-foreground">
            <p>
              To grant the initial <code className="text-foreground">ADMIN</code> role locally, run:
            </p>
            <pre className="overflow-x-auto rounded-md border border-border bg-background p-3 text-xs text-foreground">
{`cd backend
.venv\\Scripts\\python.exe -m app.scripts.grant_admin --user-id ${user?.id ?? '<USER_UUID>'} --email ${user?.email ?? '<EMAIL>'} --role ADMIN`}
            </pre>
          </CardContent>
        </Card>
      ) : isOtherError ? (
        <Card className="mt-8 border-border">
          <CardHeader>
            <CardTitle>Could not verify permissions</CardTitle>
            <CardDescription>
              {meQuery.error instanceof Error
                ? meQuery.error.message
                : 'Unable to reach the backend API. Ensure FastAPI is running on port 8000.'}
            </CardDescription>
          </CardHeader>
        </Card>
      ) : meQuery.data ? (
        <>
          <Card className="mt-8 border-primary/30 bg-accent/30">
            <CardContent className="flex items-start gap-3 py-4 text-sm">
              <ShieldCheck className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden="true" />
              <p className="text-muted-foreground">
                Verified by FastAPI against PostgreSQL (<code className="text-foreground">/api/v1/auth/me</code>).
                All role mutations are audited in <code className="text-foreground">audit_logs</code>.
              </p>
            </CardContent>
          </Card>

          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {MODULES.map((mod) => {
              const Icon = mod.icon
              const restricted = mod.adminOnly && !meQuery.data.roles.includes('ADMIN')
              const cardContent = (
                <Card
                  className={
                    restricted
                      ? 'h-full opacity-60'
                      : mod.to
                        ? 'h-full transition-colors hover:border-primary/50'
                        : 'h-full'
                  }
                >
                  <CardHeader>
                    <div className="mb-2 inline-flex size-9 items-center justify-center rounded-md bg-accent text-accent-foreground">
                      <Icon className="size-5" aria-hidden="true" />
                    </div>
                    <CardTitle>{mod.title}</CardTitle>
                    <CardDescription>
                      {restricted ? 'Requires ADMIN role.' : mod.description}
                    </CardDescription>
                  </CardHeader>
                </Card>
              )
              if (mod.to && !restricted) {
                return (
                  <Link key={mod.title} to={mod.to} className="focus-visible:outline-none">
                    {cardContent}
                  </Link>
                )
              }
              return <div key={mod.title}>{cardContent}</div>
            })}
          </div>
        </>
      ) : null}
    </section>
  )
}
