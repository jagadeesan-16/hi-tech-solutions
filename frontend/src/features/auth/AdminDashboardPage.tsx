import { Camera, Clock, LogOut, Package, ShieldCheck, Wrench } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useAuth } from './auth-context'

const MODULES = [
  {
    title: 'Products & Images',
    description: 'Create/edit products, pricing, SKU, visibility, and upload product photos (Phase 4).',
    icon: Package,
  },
  {
    title: 'Repairs & Orders',
    description: 'Review confirmed guest orders, repair bookings, status updates, and notes (Phase 4–5).',
    icon: Wrench,
  },
  {
    title: 'CCTV & Quotations',
    description: 'Review site inquiries, prepare quotations, and track approvals (Phase 5).',
    icon: Camera,
  },
]

export function AdminDashboardPage() {
  const { user, signOut, idleTimeoutMinutes } = useAuth()
  const navigate = useNavigate()
  const [signingOut, setSigningOut] = useState(false)

  const handleSignOut = async () => {
    setSigningOut(true)
    await signOut('manual')
    navigate('/admin/login', { replace: true })
  }

  return (
    <section className="mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge>Admin Session Active</Badge>
            <Badge variant="outline" className="gap-1">
              <Clock className="size-3" aria-hidden="true" />
              <span>{idleTimeoutMinutes}m idle timeout</span>
            </Badge>
          </div>
          <h1 className="mt-3 text-3xl font-bold tracking-tight text-foreground">
            Admin Console
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Signed in as <span className="font-medium text-foreground">{user?.email ?? '—'}</span>
          </p>
        </div>

        <Button variant="outline" onClick={handleSignOut} disabled={signingOut}>
          <LogOut className="size-4" aria-hidden="true" />
          <span>Sign out</span>
        </Button>
      </div>

      <Card className="mt-8 border-primary/30 bg-accent/30">
        <CardContent className="flex items-start gap-3 py-4 text-sm">
          <ShieldCheck className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden="true" />
          <p className="text-muted-foreground">
            Server-side RBAC enforcement (verifying your <code className="text-foreground">ADMIN</code> /{' '}
            <code className="text-foreground">STAFF</code> role in PostgreSQL plus audit logging)
            connects in <strong className="text-foreground">Phase 3</strong>. Public customers browse
            and place confirmed orders without logging in.
          </p>
        </CardContent>
      </Card>

      <div className="mt-8 grid gap-4 md:grid-cols-3">
        {MODULES.map((mod) => {
          const Icon = mod.icon
          return (
            <Card key={mod.title}>
              <CardHeader>
                <div className="mb-2 inline-flex size-9 items-center justify-center rounded-md bg-accent text-accent-foreground">
                  <Icon className="size-5" aria-hidden="true" />
                </div>
                <CardTitle>{mod.title}</CardTitle>
                <CardDescription>{mod.description}</CardDescription>
              </CardHeader>
            </Card>
          )
        })}
      </div>
    </section>
  )
}
