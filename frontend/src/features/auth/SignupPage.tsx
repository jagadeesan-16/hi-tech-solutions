import { zodResolver } from '@hookform/resolvers/zod'
import { CheckCircle2, Loader2 } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { useAuth } from './auth-context'
import { signupSchema, type SignupFormValues } from './auth-validation'
import { GoogleSignInButton } from './GoogleSignInButton'

export function SignupPage() {
  const { signUpWithEmail, signInWithGoogle, isConfigured } = useAuth()
  const navigate = useNavigate()
  const [formError, setFormError] = useState<string | null>(null)
  const [googleLoading, setGoogleLoading] = useState(false)
  const [verificationSent, setVerificationSent] = useState(false)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<SignupFormValues>({
    resolver: zodResolver(signupSchema),
    defaultValues: { fullName: '', email: '', password: '', confirmPassword: '' },
  })

  const onSubmit = async (values: SignupFormValues) => {
    setFormError(null)
    const result = await signUpWithEmail(values.fullName, values.email, values.password)
    if (!result.ok) {
      setFormError(result.error ?? 'Could not create account.')
      return
    }
    if (result.needsEmailVerification) {
      setVerificationSent(true)
      return
    }
    navigate('/account', { replace: true })
  }

  const handleGoogleSignIn = async () => {
    setFormError(null)
    setGoogleLoading(true)
    const result = await signInWithGoogle('/account')
    if (!result.ok) {
      setFormError(result.error ?? 'Google sign-in failed.')
      setGoogleLoading(false)
    }
  }

  if (verificationSent) {
    return (
      <section className="mx-auto max-w-md px-4 py-12 sm:py-16">
        <Card>
          <CardHeader>
            <div className="mb-2 inline-flex size-10 items-center justify-center rounded-full bg-accent text-primary">
              <CheckCircle2 className="size-5" aria-hidden="true" />
            </div>
            <h1 className="text-2xl font-semibold tracking-tight text-foreground">Verify your email</h1>
            <CardDescription>
              We sent a verification link to your email address. Open that link to activate your
              account before signing in.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link
              to="/login"
              className="inline-flex h-10 w-full items-center justify-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/90"
            >
              Return to sign in
            </Link>
          </CardContent>
        </Card>
      </section>
    )
  }

  return (
    <section className="mx-auto flex max-w-md flex-col px-4 py-12 sm:py-16">
      <Card>
        <CardHeader>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">Create account</h1>
          <CardDescription>
            Sign up as a customer to track repair requests and CCTV quotations.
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
            label="Sign up with Google"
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
              <label htmlFor="signup-name" className="text-sm font-medium text-foreground">
                Full name
              </label>
              <Input
                id="signup-name"
                autoComplete="name"
                aria-invalid={Boolean(errors.fullName)}
                {...register('fullName')}
              />
              {errors.fullName ? (
                <p role="alert" className="text-xs text-destructive">
                  {errors.fullName.message}
                </p>
              ) : null}
            </div>

            <div className="space-y-1.5">
              <label htmlFor="signup-email" className="text-sm font-medium text-foreground">
                Email
              </label>
              <Input
                id="signup-email"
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
              <label htmlFor="signup-password" className="text-sm font-medium text-foreground">
                Password
              </label>
              <Input
                id="signup-password"
                type="password"
                autoComplete="new-password"
                aria-invalid={Boolean(errors.password)}
                {...register('password')}
              />
              {errors.password ? (
                <p role="alert" className="text-xs text-destructive">
                  {errors.password.message}
                </p>
              ) : null}
            </div>

            <div className="space-y-1.5">
              <label htmlFor="signup-confirm" className="text-sm font-medium text-foreground">
                Confirm password
              </label>
              <Input
                id="signup-confirm"
                type="password"
                autoComplete="new-password"
                aria-invalid={Boolean(errors.confirmPassword)}
                {...register('confirmPassword')}
              />
              {errors.confirmPassword ? (
                <p role="alert" className="text-xs text-destructive">
                  {errors.confirmPassword.message}
                </p>
              ) : null}
            </div>

            <Button
              type="submit"
              className="h-10 w-full"
              disabled={!isConfigured || isSubmitting || googleLoading}
            >
              {isSubmitting ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : null}
              <span>Create account</span>
            </Button>
          </form>

          <p className="text-center text-sm text-muted-foreground">
            Already have an account?{' '}
            <Link to="/login" className="font-medium text-primary hover:underline">
              Sign in
            </Link>
          </p>
        </CardContent>
      </Card>
    </section>
  )
}
