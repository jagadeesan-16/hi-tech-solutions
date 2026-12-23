import { LogOut, ShieldCheck, User } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useAuth } from './auth-context'

export function AccountPage() {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()
  const [signingOut, setSigningOut] = useState(false)

  const handleSignOut = async () => {
    setSigningOut(true)
    await signOut()
    navigate('/', { replace: true })
  }

  const emailVerified = Boolean(user?.email_confirmed_at)

  return (
    <section className="mx-auto max-w-3xl px-4 py-12 sm:px-6 sm:py-16">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-foreground">My Account</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage your sign-in session. Profile, addresses, and roles sync via FastAPI in Phase 3.
          </p>
        </div>
        <Button variant="outline" onClick={handleSignOut} disabled={signingOut}>
          <LogOut className="size-4" aria-hidden="true" />
          <span>Sign out</span>
        </Button>
      </div>

      <div className="mt-8 grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="mb-1 inline-flex size-9 items-center justify-center rounded-md bg-accent text-accent-foreground">
              <User className="size-5" aria-hidden="true" />
            </div>
            <CardTitle className="text-lg">Identity</CardTitle>
            <CardDescription>Verified through Supabase Auth</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div>
              <p className="text-xs font-medium uppercase text-muted-foreground">Email</p>
              <p className="mt-0.5 font-medium text-foreground">{user?.email ?? '—'}</p>
            </div>
            <div className="flex items-center gap-2">
              <Badge variant={emailVerified ? 'default' : 'secondary'}>
                {emailVerified ? 'Email Verified' : 'Verification Pending'}
              </Badge>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="mb-1 inline-flex size-9 items-center justify-center rounded-md bg-accent text-accent-foreground">
              <ShieldCheck className="size-5" aria-hidden="true" />
            </div>
            <CardTitle className="text-lg">Application Access</CardTitle>
            <CardDescription>Server-enforced in Phase 3</CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            Application roles (<code className="text-foreground">CUSTOMER</code>,{' '}
            <code className="text-foreground">STAFF</code>,{' '}
            <code className="text-foreground">ADMIN</code>) are resolved exclusively by FastAPI from
            PostgreSQL — never from browser metadata. Role sync connects in Phase 3.
          </CardContent>
        </Card>
      </div>
    </section>
  )
}
