import type { Session, User } from '@supabase/supabase-js'
import { createContext, useContext } from 'react'

export interface AuthActionResult {
  ok: boolean
  error?: string
}

export interface AuthContextValue {
  isConfigured: boolean
  isLoading: boolean
  session: Session | null
  user: User | null
  isRecoverySession: boolean
  sessionExpired: boolean
  idleTimeoutMinutes: number
  lastActivityAt: number
  signInWithPassword: (email: string, password: string) => Promise<AuthActionResult>
  requestPasswordReset: (email: string) => Promise<AuthActionResult>
  updatePassword: (newPassword: string) => Promise<AuthActionResult>
  signOut: (reason?: 'manual' | 'expired') => Promise<AuthActionResult>
  clearExpiredFlag: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider.')
  }
  return ctx
}
