import { createBrowserRouter } from 'react-router-dom'
import { MainLayout } from '@/components/layout/MainLayout'
import { AccountPage } from '@/features/auth/AccountPage'
import { AuthCallbackPage } from '@/features/auth/AuthCallbackPage'
import { ForgotPasswordPage } from '@/features/auth/ForgotPasswordPage'
import { LoginPage } from '@/features/auth/LoginPage'
import { ProtectedRoute } from '@/features/auth/ProtectedRoute'
import { ResetPasswordPage } from '@/features/auth/ResetPasswordPage'
import { SignupPage } from '@/features/auth/SignupPage'
import { CatalogPlaceholderPage } from '@/routes/CatalogPlaceholderPage'
import { HomePage } from '@/routes/HomePage'
import { InfoPage, NotFoundPage } from '@/routes/InfoPage'
import { ServicesPage } from '@/routes/ServicesPage'

export const router = createBrowserRouter([
  {
    element: <MainLayout />,
    children: [
      { path: '/', element: <HomePage /> },
      { path: '/shop', element: <CatalogPlaceholderPage /> },
      { path: '/shop/:slug', element: <CatalogPlaceholderPage /> },
      { path: '/categories/:slug', element: <CatalogPlaceholderPage /> },
      { path: '/services', element: <ServicesPage /> },
      { path: '/services/:serviceSlug', element: <ServicesPage /> },
      {
        path: '/book-service',
        element: (
          <InfoPage
            badge="Phase 5 — Service Booking"
            title="Book a mobile or laptop repair"
            description="Online repair booking with ticket tracking and notifications is scheduled for Phase 5 once authentication and the hosted database are connected. No repair price or turnaround is quoted before inspection."
          />
        ),
      },
      {
        path: '/request-quotation',
        element: (
          <InfoPage
            badge="Phase 5 — CCTV Quotations"
            title="Request a CCTV quotation"
            description="CCTV site inquiry, review, and formal quotation acceptance will connect directly to the backend API in Phase 5."
          />
        ),
      },
      {
        path: '/about',
        element: (
          <InfoPage
            badge="About"
            title="About HI-Tech Solutions"
            description="Approved business profile, service coverage, and store hours will be loaded from business_settings once confirmed by the owner."
          />
        ),
      },
      {
        path: '/contact',
        element: (
          <InfoPage
            badge="Pending Confirmation"
            title="Contact HI-Tech Solutions"
            description="Phone, WhatsApp, email, address, map, and working hours are intentionally withheld until confirmed in business_settings before publishing."
          />
        ),
      },
      {
        path: '/faq',
        element: (
          <InfoPage
            badge="FAQ"
            title="Frequently asked questions"
            description="Owner-approved FAQs and service policies will appear here and power the AI assistant knowledge base in Phase 6."
          />
        ),
      },
      {
        path: '/privacy',
        element: (
          <InfoPage
            badge="Draft Pending Legal Review"
            title="Privacy notice"
            description="The finalized privacy notice (covering data collection, retention, access/erasure rights, and processors under India's DPDP Rules 2025) will be published after legal and owner review."
          />
        ),
      },
      {
        path: '/terms',
        element: (
          <InfoPage
            badge="Draft Pending Legal Review"
            title="Terms of service"
            description="Confirmed terms, warranty rules, and payment/return policies will be published here once approved by the owner."
          />
        ),
      },
      { path: '/login', element: <LoginPage /> },
      { path: '/signup', element: <SignupPage /> },
      { path: '/forgot-password', element: <ForgotPasswordPage /> },
      { path: '/reset-password', element: <ResetPasswordPage /> },
      { path: '/auth/callback', element: <AuthCallbackPage /> },
      {
        path: '/account',
        element: (
          <ProtectedRoute>
            <AccountPage />
          </ProtectedRoute>
        ),
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])
