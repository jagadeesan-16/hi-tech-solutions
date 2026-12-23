import type { Session } from '@supabase/supabase-js'
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { setAccessTokenProvider } from '@/lib/api-client'
import { getSupabaseClient } from '@/lib/supabase'
import { AuthContext, type AuthActionResult, type AuthContextValue } from './auth-context'
import { sanitizeNextPath, toSafeAuthErrorMessage } from './auth-validation'

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const supabase = useMemo(() => getSupabaseClient(), [])
  const [session, setSession] = useState<Session | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(supabase !== null)
  const [isRecoverySession, setIsRecoverySession] = useState(false)
  const sessionRef = useRef<Session | null>(null)

  useEffect(() => {
    sessionRef.current = session
  }, [session])

  // Provide ONLY the short-lived access token to FastAPI (never the refresh token).
  useEffect(() => {
    setAccessTokenProvider(() => sessionRef.current?.access_token ?? null)
    return () => setAccessTokenProvider(null)
  }, [])

  useEffect(() => {
    if (!supabase) {
      return
    }

    let active = true

    supabase.auth.getSession().then(({ data }) => {
      if (!active) return
      setSession(data.session ?? null)
      setIsLoading(false)
    })

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, nextSession) => {
      if (!active) return
      setSession(nextSession ?? null)
      setIsLoading(false)
      if (event === 'PASSWORD_RECOVERY') {
        setIsRecoverySession(true)
      } else if (event === 'SIGNED_OUT' || event === 'USER_UPDATED') {
        setIsRecoverySession(false)
      }
    })

    return () => {
      active = false
      subscription.unsubscribe()
    }
  }, [supabase])

  const signInWithPassword = useCallback(
    async (email: string, password: string): Promise<AuthActionResult> => {
      if (!supabase) {
        return { ok: false, error: 'Authentication is not configured in this environment.' }
      }
      const { error } = await supabase.auth.signInWithPassword({ email, password })
      if (error) {
        return { ok: false, error: toSafeAuthErrorMessage(error.message) }
      }
      return { ok: true }
    },
    [supabase]
  )

  const signUpWithEmail = useCallback(
    async (fullName: string, email: string, password: string): Promise<AuthActionResult> => {
      if (!supabase) {
        return { ok: false, error: 'Authentication is not configured in this environment.' }
      }
      const emailRedirectTo = `${window.location.origin}/auth/callback`
      const { data, error } = await supabase.auth.signUp({
        email,
        password,
        options: {
          emailRedirectTo,
          data: {
            full_name: fullName,
          },
        },
      })
      if (error) {
        return { ok: false, error: toSafeAuthErrorMessage(error.message) }
      }
      return {
        ok: true,
        needsEmailVerification: !data.session,
      }
    },
    [supabase]
  )

  const signInWithGoogle = useCallback(
    async (nextPath?: string): Promise<AuthActionResult> => {
      if (!supabase) {
        return { ok: false, error: 'Authentication is not configured in this environment.' }
      }
      const safeNext = sanitizeNextPath(nextPath, '/account')
      const redirectTo = `${window.location.origin}/auth/callback?next=${encodeURIComponent(safeNext)}`
      const { error } = await supabase.auth.signInWithOAuth({
        provider: 'google',
        options: {
          redirectTo,
          // Basic sign-in identity scopes only.
          scopes: 'openid email profile',
        },
      })
      if (error) {
        return { ok: false, error: toSafeAuthErrorMessage(error.message) }
      }
      return { ok: true }
    },
    [supabase]
  )

  const requestPasswordReset = useCallback(
    async (email: string): Promise<AuthActionResult> => {
      if (!supabase) {
        return { ok: false, error: 'Authentication is not configured in this environment.' }
      }
      const redirectTo = `${window.location.origin}/reset-password`
      const { error } = await supabase.auth.resetPasswordForEmail(email, { redirectTo })
      if (error) {
        return { ok: false, error: toSafeAuthErrorMessage(error.message) }
      }
      return { ok: true }
    },
    [supabase]
  )

  const updatePassword = useCallback(
    async (newPassword: string): Promise<AuthActionResult> => {
      if (!supabase) {
        return { ok: false, error: 'Authentication is not configured in this environment.' }
      }
      const { error } = await supabase.auth.updateUser({ password: newPassword })
      if (error) {
        return { ok: false, error: toSafeAuthErrorMessage(error.message) }
      }
      setIsRecoverySession(false)
      return { ok: true }
    },
    [supabase]
  )

  const signOut = useCallback(async (): Promise<AuthActionResult> => {
    if (!supabase) {
      setSession(null)
      return { ok: true }
    }
    const { error } = await supabase.auth.signOut()
    if (error) {
      return { ok: false, error: toSafeAuthErrorMessage(error.message) }
    }
    return { ok: true }
  }, [supabase])

  const value = useMemo<AuthContextValue>(
    () => ({
      isConfigured: supabase !== null,
      isLoading,
      session,
      user: session?.user ?? null,
      isRecoverySession,
      signInWithPassword,
      signUpWithEmail,
      signInWithGoogle,
      requestPasswordReset,
      updatePassword,
      signOut,
    }),
    [
      supabase,
      isLoading,
      session,
      isRecoverySession,
      signInWithPassword,
      signUpWithEmail,
      signInWithGoogle,
      requestPasswordReset,
      updatePassword,
      signOut,
    ]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
