import { describe, expect, it } from 'vitest'
import {
  forgotPasswordSchema,
  loginSchema,
  resetPasswordSchema,
  sanitizeNextPath,
  signupSchema,
  toSafeAuthErrorMessage,
} from './auth-validation'

describe('sanitizeNextPath', () => {
  it('allows safe relative paths', () => {
    expect(sanitizeNextPath('/account')).toBe('/account')
    expect(sanitizeNextPath('/shop/usb-c-cable?page=2')).toBe('/shop/usb-c-cable?page=2')
  })

  it('rejects open redirects and falls back safely', () => {
    expect(sanitizeNextPath('https://evil.example/phish')).toBe('/account')
    expect(sanitizeNextPath('//evil.example/phish')).toBe('/account')
    expect(sanitizeNextPath('/\\evil.example')).toBe('/account')
    expect(sanitizeNextPath('javascript:alert(1)')).toBe('/account')
    expect(sanitizeNextPath(null)).toBe('/account')
  })
})

describe('auth validation schemas', () => {
  it('validates login input', () => {
    expect(loginSchema.safeParse({ email: 'user@example.com', password: 'secret' }).success).toBe(true)
    expect(loginSchema.safeParse({ email: 'bad', password: '' }).success).toBe(false)
  })

  it('rejects mismatched signup passwords and short passwords', () => {
    expect(
      signupSchema.safeParse({
        fullName: 'Test User',
        email: 'user@example.com',
        password: 'strongpassword',
        confirmPassword: 'differentpassword',
      }).success
    ).toBe(false)

    expect(
      signupSchema.safeParse({
        fullName: 'Test User',
        email: 'user@example.com',
        password: 'short',
        confirmPassword: 'short',
      }).success
    ).toBe(false)

    expect(
      signupSchema.safeParse({
        fullName: 'Test User',
        email: 'user@example.com',
        password: 'strongpassword',
        confirmPassword: 'strongpassword',
      }).success
    ).toBe(true)
  })

  it('validates forgot and reset password schemas', () => {
    expect(forgotPasswordSchema.safeParse({ email: 'user@example.com' }).success).toBe(true)
    expect(forgotPasswordSchema.safeParse({ email: 'not-email' }).success).toBe(false)
    expect(resetPasswordSchema.safeParse({ password: 'newpassword1', confirmPassword: 'newpassword1' }).success).toBe(true)
    expect(resetPasswordSchema.safeParse({ password: 'newpassword1', confirmPassword: 'mismatch' }).success).toBe(false)
  })
})

describe('toSafeAuthErrorMessage', () => {
  it('maps known Supabase errors safely without exposing internals', () => {
    expect(toSafeAuthErrorMessage('Invalid login credentials')).toMatch(/incorrect email or password/i)
    expect(toSafeAuthErrorMessage('Email not confirmed')).toMatch(/verify your email/i)
    expect(toSafeAuthErrorMessage('Provider is not enabled')).toMatch(/google sign-in is not enabled/i)
    expect(toSafeAuthErrorMessage('SELECT * FROM auth.users failed')).toBe(
      'Authentication could not be completed. Please try again.'
    )
  })
})
