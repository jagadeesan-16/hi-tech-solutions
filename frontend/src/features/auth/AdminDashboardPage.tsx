import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, Bot, Camera, FileSpreadsheet, LogOut, Package, Settings, Users, Wrench } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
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
    description: 'Live shop reports, low-stock alerts, product search, and help guides.',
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
    description: 'Manage team access and review account activity history.',
    icon: Users,
    adminOnly: true,
    to: '/admin/users',
  },
  {
    title: 'Reports & Downloads',
    description: 'Sales summary, customer purchases, repairs, and Excel/CSV exports.',
    icon: FileSpreadsheet,
    adminOnly: true,
    to: '/admin/reports',
  },
]

export function AdminDashboardPage() {
  const { user, signOut } = useAuth()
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

  // If backend returns 403 (valid login but NOT an active Admin/Staff), sign out cleanly and redirect with message.
  useEffect(() => {
    if (meQuery.error instanceof ApiError && meQuery.error.kind === 'forbidden') {
      void signOut('manual').then(() => {
        navigate('/admin/login?reason=not_admin', { replace: true })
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
              <Badge variant="outline">Checking access</Badge>
            )}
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
              This account does not have active Admin or Staff access yet. Please contact the store owner.
            </CardDescription>
          </CardHeader>
        </Card>
      ) : isOtherError ? (
        <Card className="mt-8 border-border">
          <CardHeader>
            <CardTitle>Could not verify permissions</CardTitle>
            <CardDescription>
              {meQuery.error instanceof Error
                ? meQuery.error.message
                : 'Unable to connect right now. Please try again in a moment.'}
            </CardDescription>
          </CardHeader>
        </Card>
      ) : meQuery.data ? (
        <>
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
