import { zodResolver } from '@hookform/resolvers/zod'
import { Clock, Loader2, Shield, ShieldAlert } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { useAuth } from './auth-context'
import {
  adminLoginSchema,
  sanitizeAdminNextPath,
  type AdminLoginFormValues,
} from './auth-validation'

export function AdminLoginPage() {
  const { signInWithPassword, isConfigured, sessionExpired, clearExpiredFlag } = useAuth()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const nextPath = sanitizeAdminNextPath(searchParams.get('next'), '/admin')
  const showExpiredBanner =
    sessionExpired || searchParams.get('reason') === 'session_expired'
  const showNotAdminBanner = searchParams.get('reason') === 'not_admin'

  const [formError, setFormError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<AdminLoginFormValues>({
    resolver: zodResolver(adminLoginSchema),
    defaultValues: { email: '', password: '' },
  })

  const onSubmit = async (values: AdminLoginFormValues) => {
    setFormError(null)
    clearExpiredFlag()
    const result = await signInWithPassword(values.email, values.password)
    if (!result.ok) {
      setFormError(result.error ?? 'Unable to sign in.')
      return
    }
    navigate(nextPath, { replace: true })
  }

  return (
    <section className="mx-auto flex max-w-md flex-col px-4 py-12 sm:py-16">
      <Card>
        <CardHeader>
          <div className="mb-2 inline-flex size-10 items-center justify-center rounded-md bg-accent text-primary">
            <Shield className="size-5" aria-hidden="true" />
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">Admin Sign In</h1>
          <CardDescription>
            Sign in with your HI-Tech-IT-Solutions admin or staff account.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {showNotAdminBanner ? (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              <ShieldAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              <p>Access denied. This account does not have Admin or Staff access.</p>
            </div>
          ) : null}

          {showExpiredBanner ? (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-md border border-border bg-accent/60 px-3 py-2 text-sm text-foreground"
            >
              <Clock className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
              <p>Your session expired after inactivity. Please sign in again.</p>
            </div>
          ) : null}

          {!isConfigured ? (
            <p
              role="alert"
              className="rounded-md border border-border bg-muted px-3 py-2 text-sm text-muted-foreground"
            >
              Admin authentication is not configured in this environment.
            </p>
          ) : null}

          {formError ? (
            <p
              role="alert"
              className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              {formError}
            </p>
          ) : null}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            <div className="space-y-1.5">
              <label htmlFor="admin-email" className="text-sm font-medium text-foreground">
                Admin email
              </label>
              <Input
                id="admin-email"
                type="email"
                autoComplete="email"
                aria-invalid={Boolean(errors.email)}
                {...register('email')}
              />
              {errors.email ? (
                <p role="alert" className="text-xs text-destructive">
                  {errors.email.message}
                </p>
              ) : null}
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label htmlFor="admin-password" className="text-sm font-medium text-foreground">
                  Password
                </label>
                <Link
                  to="/admin/forgot-password"
                  className="text-xs font-medium text-primary hover:underline"
                >
                  Forgot password?
                </Link>
              </div>
              <Input
                id="admin-password"
                type="password"
                autoComplete="current-password"
                aria-invalid={Boolean(errors.password)}
                {...register('password')}
              />
              {errors.password ? (
                <p role="alert" className="text-xs text-destructive">
                  {errors.password.message}
                </p>
              ) : null}
            </div>

            <Button type="submit" className="h-10 w-full" disabled={!isConfigured || isSubmitting}>
              {isSubmitting ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : null}
              <span>Sign in to Admin</span>
            </Button>
          </form>

          <p className="text-center text-xs text-muted-foreground">
            Authorized Admin &amp; Staff only.{' '}
            <Link to="/" className="font-medium text-primary hover:underline">
              Return to Home
            </Link>
          </p>
        </CardContent>
      </Card>
    </section>
  )
}
