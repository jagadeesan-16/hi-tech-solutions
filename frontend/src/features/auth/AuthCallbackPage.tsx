import { Loader2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Card, CardContent, CardDescription, CardHeader } from '@/components/ui/card'
import { getSupabaseClient } from '@/lib/supabase'
import { sanitizeNextPath } from './auth-validation'

export function AuthCallbackPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    const nextPath = sanitizeNextPath(searchParams.get('next'), '/account')
    const errorParam = searchParams.get('error')
    const code = searchParams.get('code')

    if (errorParam) {
      Promise.resolve().then(() => {
        if (active) {
          setErrorMessage('Sign-in was cancelled or could not be completed.')
        }
      })
      return () => {
        active = false
      }
    }

    const supabase = getSupabaseClient()
    if (!supabase) {
      Promise.resolve().then(() => {
        if (active) {
          setErrorMessage('Authentication is not configured in this environment.')
        }
      })
      return () => {
        active = false
      }
    }

    const complete = async () => {
      if (code) {
        const { error } = await supabase.auth.exchangeCodeForSession(code)
        if (!active) return
        if (error) {
          setErrorMessage('The sign-in link is invalid or has expired.')
          return
        }
      } else {
        await supabase.auth.getSession()
      }
      if (active) {
        navigate(nextPath, { replace: true })
      }
    }

    complete()
    return () => {
      active = false
    }
  }, [navigate, searchParams])

  if (errorMessage) {
    return (
      <section className="mx-auto max-w-md px-4 py-12 sm:py-16">
        <Card>
          <CardHeader>
            <h1 className="text-xl font-semibold tracking-tight text-foreground">Sign-in incomplete</h1>
            <CardDescription>{errorMessage}</CardDescription>
          </CardHeader>
          <CardContent>
            <Link
              to="/login"
              className="inline-flex h-10 w-full items-center justify-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/90"
            >
              Back to sign in
            </Link>
          </CardContent>
        </Card>
      </section>
    )
  }

  return (
    <section className="mx-auto flex min-h-[40vh] max-w-md flex-col items-center justify-center gap-3 px-4 py-16">
      <Loader2 className="size-6 animate-spin text-primary" aria-hidden="true" />
      <p className="text-sm text-muted-foreground">Completing sign-in…</p>
    </section>
  )
}
