import { zodResolver } from '@hookform/resolvers/zod'
import { CheckCircle2, Loader2 } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { useAuth } from './auth-context'
import { resetPasswordSchema, type ResetPasswordFormValues } from './auth-validation'

export function ResetPasswordPage() {
  const { updatePassword, isConfigured, user, isLoading } = useAuth()
  const [formError, setFormError] = useState<string | null>(null)
  const [updated, setUpdated] = useState(false)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ResetPasswordFormValues>({
    resolver: zodResolver(resetPasswordSchema),
    defaultValues: { password: '', confirmPassword: '' },
  })

  const onSubmit = async (values: ResetPasswordFormValues) => {
    setFormError(null)
    const result = await updatePassword(values.password)
    if (!result.ok) {
      setFormError(result.error ?? 'Could not update password.')
      return
    }
    setUpdated(true)
  }

  return (
    <section className="mx-auto max-w-md px-4 py-12 sm:py-16">
      <Card>
        <CardHeader>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">Choose a new password</h1>
          <CardDescription>
            Enter a new password (at least 8 characters) for your account.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {updated ? (
            <div className="space-y-4">
              <div className="flex items-start gap-2.5 rounded-md border border-border bg-accent/60 p-3 text-sm text-foreground">
                <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
                <p>Your password has been updated successfully.</p>
              </div>
              <Link
                to="/admin"
                className="inline-flex h-10 w-full items-center justify-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/90"
              >
                Go to admin console
              </Link>
            </div>
          ) : isLoading ? (
            <div className="flex justify-center py-6">
              <Loader2 className="size-6 animate-spin text-muted-foreground" aria-label="Loading" />
            </div>
          ) : !user ? (
            <div className="space-y-4">
              <p className="text-sm text-muted-foreground">
                This recovery link is missing, expired, or has already been used. Request a new
                reset link to continue.
              </p>
              <Link
                to="/admin/forgot-password"
                className="inline-flex h-10 w-full items-center justify-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/90"
              >
                Request new link
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
              {formError ? (
                <p
                  role="alert"
                  className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive"
                >
                  {formError}
                </p>
              ) : null}

              <div className="space-y-1.5">
                <label htmlFor="reset-password" className="text-sm font-medium text-foreground">
                  New password
                </label>
                <Input
                  id="reset-password"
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
                <label htmlFor="reset-confirm" className="text-sm font-medium text-foreground">
                  Confirm new password
                </label>
                <Input
                  id="reset-confirm"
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

              <Button type="submit" className="h-10 w-full" disabled={!isConfigured || isSubmitting}>
                {isSubmitting ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : null}
                <span>Update password</span>
              </Button>
            </form>
          )}
        </CardContent>
      </Card>
    </section>
  )
}
