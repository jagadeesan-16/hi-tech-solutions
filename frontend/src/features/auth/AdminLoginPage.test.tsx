import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { AdminLoginPage } from './AdminLoginPage'
import { AuthProvider } from './AuthProvider'

vi.mock('@/lib/supabase', () => ({
  getSupabaseClient: () => null,
}))

describe('AdminLoginPage', () => {
  it('renders admin email/password form only — no Google, no signup, no phone OTP', () => {
    render(
      <MemoryRouter initialEntries={['/admin/login']}>
        <AuthProvider>
          <AdminLoginPage />
        </AuthProvider>
      </MemoryRouter>
    )

    expect(screen.getByRole('heading', { name: /admin sign in/i })).toBeInTheDocument()
    expect(screen.getByLabelText(/admin email/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /sign in to admin/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /forgot password/i })).toBeInTheDocument()
    expect(screen.queryByText(/30 minutes of inactivity/i)).not.toBeInTheDocument()

    expect(screen.queryByText(/google/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/create an account/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/sign up/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/otp/i)).not.toBeInTheDocument()
  })

  it('shows session expired alert when redirected after expiry', () => {
    render(
      <MemoryRouter initialEntries={['/admin/login?reason=session_expired']}>
        <AuthProvider>
          <AdminLoginPage />
        </AuthProvider>
      </MemoryRouter>
    )

    expect(screen.getByText(/your session expired after inactivity/i)).toBeInTheDocument()
  })

  it('shows access denied alert when redirected for non-admin account', () => {
    render(
      <MemoryRouter initialEntries={['/admin/login?reason=not_admin']}>
        <AuthProvider>
          <AdminLoginPage />
        </AuthProvider>
      </MemoryRouter>
    )

    expect(screen.getByText(/access denied\. this account does not have admin or staff access/i)).toBeInTheDocument()
  })
})
