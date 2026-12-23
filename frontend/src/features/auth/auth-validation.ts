import { z } from 'zod'

export const loginSchema = z.object({
  email: z.string().trim().email('Enter a valid email address.'),
  password: z.string().min(1, 'Enter your password.'),
})

export const signupSchema = z
  .object({
    fullName: z
      .string()
      .trim()
      .min(2, 'Enter your name (at least 2 characters).')
      .max(120, 'Name is too long.'),
    email: z.string().trim().email('Enter a valid email address.'),
    password: z
      .string()
      .min(8, 'Password must be at least 8 characters.')
      .max(128, 'Password is too long.'),
    confirmPassword: z.string(),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: 'Passwords do not match.',
    path: ['confirmPassword'],
  })

export const forgotPasswordSchema = z.object({
  email: z.string().trim().email('Enter a valid email address.'),
})

export const resetPasswordSchema = z
  .object({
    password: z
      .string()
      .min(8, 'Password must be at least 8 characters.')
      .max(128, 'Password is too long.'),
    confirmPassword: z.string(),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: 'Passwords do not match.',
    path: ['confirmPassword'],
  })

export type LoginFormValues = z.infer<typeof loginSchema>
export type SignupFormValues = z.infer<typeof signupSchema>
export type ForgotPasswordFormValues = z.infer<typeof forgotPasswordSchema>
export type ResetPasswordFormValues = z.infer<typeof resetPasswordSchema>

/**
 * Prevent open redirects by allowing only relative same-origin paths
 * starting with a single forward slash.
 */
export function sanitizeNextPath(raw: string | null | undefined, fallback = '/account'): string {
  if (!raw) return fallback
  const trimmed = raw.trim()
  if (!trimmed.startsWith('/') || trimmed.startsWith('//') || trimmed.startsWith('/\\')) {
    return fallback
  }
  if (trimmed.includes('://')) {
    return fallback
  }
  return trimmed
}

/**
 * Map Supabase Auth error messages to clear, user-safe feedback.
 */
export function toSafeAuthErrorMessage(rawMessage: string | undefined | null): string {
  const msg = (rawMessage ?? '').toLowerCase()
  if (msg.includes('invalid login credentials')) {
    return 'Incorrect email or password.'
  }
  if (msg.includes('email not confirmed')) {
    return 'Please verify your email address before signing in.'
  }
  if (msg.includes('rate limit') || msg.includes('too many requests')) {
    return 'Too many attempts. Please wait a moment and try again.'
  }
  if (msg.includes('user already registered')) {
    return 'An account with this email may already exist. Try signing in or resetting your password.'
  }
  if (msg.includes('password')) {
    return 'Please choose a stronger password (at least 8 characters).'
  }
  if (msg.includes('provider is not enabled')) {
    return 'Google sign-in is not enabled in this environment yet.'
  }
  return 'Authentication could not be completed. Please try again.'
}
