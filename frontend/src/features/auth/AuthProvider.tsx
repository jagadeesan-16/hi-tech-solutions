import type { Session } from '@supabase/supabase-js'
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { setAccessTokenProvider } from '@/lib/api-client'
import { getSupabaseClient } from '@/lib/supabase'
import { AuthContext, type AuthActionResult, type AuthContextValue } from './auth-context'
import { toSafeAuthErrorMessage } from './auth-validation'

const IDLE_TIMEOUT_MINUTES = 30
const IDLE_TIMEOUT_MS = IDLE_TIMEOUT_MINUTES * 60 * 1000
const ACTIVITY_EVENTS = ['pointerdown', 'keydown', 'scroll', 'touchstart'] as const

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const supabase = useMemo(() => getSupabaseClient(), [])
  const [session, setSession] = useState<Session | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(supabase !== null)
  const [isRecoverySession, setIsRecoverySession] = useState(false)
  const [sessionExpired, setSessionExpired] = useState(false)
  const [lastActivityAt, setLastActivityAt] = useState<number>(() => Date.now())
  const sessionRef = useRef<Session | null>(null)

  useEffect(() => {
    sessionRef.current = session
  }, [session])

  // Provide ONLY the short-lived access token to FastAPI (never the refresh token).
  useEffect(() => {
    setAccessTokenProvider(() => sessionRef.current?.access_token ?? null)
    return () => setAccessTokenProvider(null)
  }, [])

  const signOut = useCallback(
    async (reason: 'manual' | 'expired' = 'manual'): Promise<AuthActionResult> => {
      if (reason === 'expired') {
        setSessionExpired(true)
      } else {
        setSessionExpired(false)
      }
      if (!supabase) {
        setSession(null)
        return { ok: true }
      }
      const { error } = await supabase.auth.signOut()
      setSession(null)
      if (error) {
        return { ok: false, error: toSafeAuthErrorMessage(error.message) }
      }
      return { ok: true }
    },
    [supabase]
  )

  useEffect(() => {
    if (!supabase) {
      return
    }

    let active = true

    supabase.auth.getSession().then(({ data }) => {
      if (!active) return
      const current = data.session ?? null
      // Guard against stale expired sessions restored on load.
      if (current?.expires_at && current.expires_at * 1000 <= Date.now()) {
        void supabase.auth.signOut()
        setSession(null)
        setSessionExpired(true)
      } else {
        setSession(current)
      }
      setIsLoading(false)
    })

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, nextSession) => {
      if (!active) return
      setSession(nextSession ?? null)
      setIsLoading(false)
      if (event === 'SIGNED_IN') {
        setSessionExpired(false)
        setLastActivityAt(Date.now())
      } else if (event === 'PASSWORD_RECOVERY') {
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

  // Track admin activity and automatically expire idle sessions.
  useEffect(() => {
    if (!session) {
      return
    }

    const markActive = () => {
      setLastActivityAt(Date.now())
    }

    for (const evt of ACTIVITY_EVENTS) {
      window.addEventListener(evt, markActive, { passive: true })
    }

    const checkInterval = window.setInterval(() => {
      const now = Date.now()
      const idleExceeded = now - lastActivityAt >= IDLE_TIMEOUT_MS
      const jwtExpired = Boolean(session.expires_at && session.expires_at * 1000 <= now)
      if (idleExceeded || jwtExpired) {
        void signOut('expired')
      }
    }, 30_000)

    return () => {
      for (const evt of ACTIVITY_EVENTS) {
        window.removeEventListener(evt, markActive)
      }
      window.clearInterval(checkInterval)
    }
  }, [session, lastActivityAt, signOut])

  const signInWithPassword = useCallback(
    async (email: string, password: string): Promise<AuthActionResult> => {
      if (!supabase) {
        return { ok: false, error: 'Admin authentication is not configured in this environment.' }
      }
      const { error } = await supabase.auth.signInWithPassword({ email, password })
      if (error) {
        return { ok: false, error: toSafeAuthErrorMessage(error.message) }
      }
      setSessionExpired(false)
      setLastActivityAt(Date.now())
      return { ok: true }
    },
    [supabase]
  )

  const requestPasswordReset = useCallback(
    async (email: string): Promise<AuthActionResult> => {
      if (!supabase) {
        return { ok: false, error: 'Admin authentication is not configured in this environment.' }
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
        return { ok: false, error: 'Admin authentication is not configured in this environment.' }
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

  const clearExpiredFlag = useCallback(() => {
    setSessionExpired(false)
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      isConfigured: supabase !== null,
      isLoading,
      session,
      user: session?.user ?? null,
      isRecoverySession,
      sessionExpired,
      idleTimeoutMinutes: IDLE_TIMEOUT_MINUTES,
      lastActivityAt,
      signInWithPassword,
      requestPasswordReset,
      updatePassword,
      signOut,
      clearExpiredFlag,
    }),
    [
      supabase,
      isLoading,
      session,
      isRecoverySession,
      sessionExpired,
      lastActivityAt,
      signInWithPassword,
      requestPasswordReset,
      updatePassword,
      signOut,
      clearExpiredFlag,
    ]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
