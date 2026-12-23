import { createBrowserRouter } from 'react-router-dom'
import { MainLayout } from '@/components/layout/MainLayout'
import { AdminDashboardPage } from '@/features/auth/AdminDashboardPage'
import { AdminLoginPage } from '@/features/auth/AdminLoginPage'
import { ForgotPasswordPage } from '@/features/auth/ForgotPasswordPage'
import { ProtectedRoute } from '@/features/auth/ProtectedRoute'
import { ResetPasswordPage } from '@/features/auth/ResetPasswordPage'
import { AdminProductsPage } from '@/features/catalog/AdminProductsPage'
import { ProductDetailPage } from '@/features/catalog/ProductDetailPage'
import { ShopPage } from '@/features/catalog/ShopPage'
import { HomePage } from '@/routes/HomePage'
import { InfoPage, NotFoundPage } from '@/routes/InfoPage'
import { ServicesPage } from '@/routes/ServicesPage'

export const router = createBrowserRouter([
  {
    element: <MainLayout />,
    children: [
      { path: '/', element: <HomePage /> },
      { path: '/shop', element: <ShopPage /> },
      { path: '/shop/:slug', element: <ProductDetailPage /> },
      { path: '/categories/:slug', element: <ShopPage /> },
      { path: '/services', element: <ServicesPage /> },
      { path: '/services/:serviceSlug', element: <ServicesPage /> },
      {
        path: '/book-service',
        element: (
          <InfoPage
            badge="Phase 5 — Guest Service Booking"
            title="Book a mobile or laptop repair"
            description="Submit repair requests directly with no login required — every request includes a mandatory Review & Confirm step before submission and a reference ticket number. No repair price or turnaround is quoted before inspection."
          />
        ),
      },
      {
        path: '/request-quotation',
        element: (
          <InfoPage
            badge="Phase 5 — Guest CCTV Quotations"
            title="Request a CCTV quotation"
            description="Submit CCTV site inquiries directly with no account needed, confirm your details before submitting, and track via your quotation reference."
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
      { path: '/admin/login', element: <AdminLoginPage /> },
      { path: '/admin/forgot-password', element: <ForgotPasswordPage /> },
      { path: '/reset-password', element: <ResetPasswordPage /> },
      {
        path: '/admin',
        element: (
          <ProtectedRoute>
            <AdminDashboardPage />
          </ProtectedRoute>
        ),
      },
      {
        path: '/admin/products',
        element: (
          <ProtectedRoute>
            <AdminProductsPage />
          </ProtectedRoute>
        ),
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])
