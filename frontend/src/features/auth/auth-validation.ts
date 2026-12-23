import { z } from 'zod'

export const adminLoginSchema = z.object({
  email: z.string().trim().email('Enter a valid admin email address.'),
  password: z.string().min(1, 'Enter your password.'),
})

export const forgotPasswordSchema = z.object({
  email: z.string().trim().email('Enter a valid admin email address.'),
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

export type AdminLoginFormValues = z.infer<typeof adminLoginSchema>
export type ForgotPasswordFormValues = z.infer<typeof forgotPasswordSchema>
export type ResetPasswordFormValues = z.infer<typeof resetPasswordSchema>

/**
 * Prevent open redirects by allowing only relative same-origin admin paths.
 */
export function sanitizeAdminNextPath(raw: string | null | undefined, fallback = '/admin'): string {
  if (!raw) return fallback
  const trimmed = raw.trim()
  if (!trimmed.startsWith('/admin') || trimmed.startsWith('//') || trimmed.includes('://')) {
    return fallback
  }
  if (trimmed === '/admin/login' || trimmed.startsWith('/admin/login?')) {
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
  if (msg.includes('rate limit') || msg.includes('too many requests')) {
    return 'Too many attempts. Please wait a moment and try again.'
  }
  if (msg.includes('password')) {
    return 'Please choose a stronger password (at least 8 characters).'
  }
  return 'Sign-in could not be completed. Please try again.'
}
