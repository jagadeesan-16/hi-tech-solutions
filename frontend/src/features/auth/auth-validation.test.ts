import { describe, expect, it } from 'vitest'
import {
  adminLoginSchema,
  forgotPasswordSchema,
  resetPasswordSchema,
  sanitizeAdminNextPath,
  toSafeAuthErrorMessage,
} from './auth-validation'

describe('sanitizeAdminNextPath', () => {
  it('allows safe same-origin admin paths', () => {
    expect(sanitizeAdminNextPath('/admin')).toBe('/admin')
    expect(sanitizeAdminNextPath('/admin/products')).toBe('/admin/products')
  })

  it('rejects non-admin paths, login loops, and open redirects', () => {
    expect(sanitizeAdminNextPath('https://evil.example/admin')).toBe('/admin')
    expect(sanitizeAdminNextPath('//evil.example')).toBe('/admin')
    expect(sanitizeAdminNextPath('/shop')).toBe('/admin')
    expect(sanitizeAdminNextPath('/admin/login')).toBe('/admin')
    expect(sanitizeAdminNextPath('/admin/login?reason=session_expired')).toBe('/admin')
    expect(sanitizeAdminNextPath(null)).toBe('/admin')
  })
})

describe('admin auth validation schemas', () => {
  it('validates admin login input', () => {
    expect(
      adminLoginSchema.safeParse({ email: 'admin@example.com', password: 'secret' }).success
    ).toBe(true)
    expect(adminLoginSchema.safeParse({ email: 'bad', password: '' }).success).toBe(false)
  })

  it('validates forgot and reset password schemas', () => {
    expect(forgotPasswordSchema.safeParse({ email: 'admin@example.com' }).success).toBe(true)
    expect(forgotPasswordSchema.safeParse({ email: 'not-email' }).success).toBe(false)
    expect(
      resetPasswordSchema.safeParse({
        password: 'newpassword1',
        confirmPassword: 'newpassword1',
      }).success
    ).toBe(true)
    expect(
      resetPasswordSchema.safeParse({
        password: 'newpassword1',
        confirmPassword: 'mismatch',
      }).success
    ).toBe(false)
  })
})

describe('toSafeAuthErrorMessage', () => {
  it('maps known Supabase errors safely without exposing internals', () => {
    expect(toSafeAuthErrorMessage('Invalid login credentials')).toMatch(
      /incorrect email or password/i
    )
    expect(toSafeAuthErrorMessage('Too many requests')).toMatch(/too many attempts/i)
    expect(toSafeAuthErrorMessage('SELECT * FROM auth.users failed')).toBe(
      'Sign-in could not be completed. Please try again.'
    )
  })
})
