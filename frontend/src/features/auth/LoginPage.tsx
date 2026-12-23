import { zodResolver } from '@hookform/resolvers/zod'
import { Loader2 } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { useAuth } from './auth-context'
import { loginSchema, sanitizeNextPath, type LoginFormValues } from './auth-validation'
import { GoogleSignInButton } from './GoogleSignInButton'

export function LoginPage() {
  const { signInWithPassword, signInWithGoogle, isConfigured } = useAuth()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const nextPath = sanitizeNextPath(searchParams.get('next'), '/account')

  const [formError, setFormError] = useState<string | null>(null)
  const [googleLoading, setGoogleLoading] = useState(false)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  })

  const onSubmit = async (values: LoginFormValues) => {
    setFormError(null)
    const result = await signInWithPassword(values.email, values.password)
    if (!result.ok) {
      setFormError(result.error ?? 'Unable to sign in.')
      return
    }
    navigate(nextPath, { replace: true })
  }

  const handleGoogleSignIn = async () => {
    setFormError(null)
    setGoogleLoading(true)
    const result = await signInWithGoogle(nextPath)
    if (!result.ok) {
      setFormError(result.error ?? 'Google sign-in failed.')
      setGoogleLoading(false)
    }
  }

  return (
    <section className="mx-auto flex max-w-md flex-col px-4 py-12 sm:py-16">
      <Card>
        <CardHeader>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">Sign in</h1>
          <CardDescription>
            Access your HI-Tech Solutions account, repairs, and requests.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          {!isConfigured ? (
            <p
              role="alert"
              className="rounded-md border border-border bg-muted px-3 py-2 text-sm text-muted-foreground"
            >
              Authentication is not configured in this environment.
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

          <GoogleSignInButton
            loading={googleLoading}
            disabled={!isConfigured || isSubmitting}
            onClick={handleGoogleSignIn}
          />

          <div className="relative flex items-center">
            <div className="w-full border-t border-border" />
            <span className="shrink-0 bg-card px-3 text-xs uppercase text-muted-foreground">
              Or with email
            </span>
            <div className="w-full border-t border-border" />
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            <div className="space-y-1.5">
              <label htmlFor="login-email" className="text-sm font-medium text-foreground">
                Email
              </label>
              <Input
                id="login-email"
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
                <label htmlFor="login-password" className="text-sm font-medium text-foreground">
                  Password
                </label>
                <Link
                  to="/forgot-password"
                  className="text-xs font-medium text-primary hover:underline"
                >
                  Forgot password?
                </Link>
              </div>
              <Input
                id="login-password"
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

            <Button
              type="submit"
              className="h-10 w-full"
              disabled={!isConfigured || isSubmitting || googleLoading}
            >
              {isSubmitting ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : null}
              <span>Sign in</span>
            </Button>
          </form>

          <p className="text-center text-sm text-muted-foreground">
            New to HI-Tech Solutions?{' '}
            <Link to="/signup" className="font-medium text-primary hover:underline">
              Create an account
            </Link>
          </p>
        </CardContent>
      </Card>
    </section>
  )
}
