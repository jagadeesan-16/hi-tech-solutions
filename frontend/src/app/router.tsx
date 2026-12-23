import type { ReactNode } from 'react'
import { createBrowserRouter } from 'react-router-dom'
import { MainLayout } from '@/components/layout/MainLayout'
import { ProtectedRoute } from '@/features/auth/ProtectedRoute'
import { HomePage } from '@/routes/HomePage'
import { InfoPage, NotFoundPage } from '@/routes/InfoPage'
import {
  AboutPage,
  AdminAssistantPage,
  AdminDashboardPage,
  AdminLoginPage,
  AdminProductsPage,
  AdminSettingsPage,
  AdminUsersPage,
  BookRepairPage,
  ContactPage,
  ForgotPasswordPage,
  PrivacyPage,
  ProductDetailPage,
  RequestQuotationPage,
  ResetPasswordPage,
  RouteLoader,
  ServicesPage,
  ShopPage,
  StaffOperationsPage,
  TermsPage,
  TrackRequestPage,
} from './lazy-routes'

function protectedLazy(element: ReactNode) {
  return (
    <ProtectedRoute>
      <RouteLoader>{element}</RouteLoader>
    </ProtectedRoute>
  )
}

export const router = createBrowserRouter([
  {
    element: <MainLayout />,
    children: [
      { path: '/', element: <HomePage /> },
      { path: '/shop', element: <RouteLoader><ShopPage /></RouteLoader> },
      { path: '/shop/:slug', element: <RouteLoader><ProductDetailPage /></RouteLoader> },
      { path: '/categories/:slug', element: <RouteLoader><ShopPage /></RouteLoader> },
      { path: '/services', element: <RouteLoader><ServicesPage /></RouteLoader> },
      { path: '/services/:serviceSlug', element: <RouteLoader><ServicesPage /></RouteLoader> },
      { path: '/book-service', element: <RouteLoader><BookRepairPage /></RouteLoader> },
      { path: '/request-quotation', element: <RouteLoader><RequestQuotationPage /></RouteLoader> },
      { path: '/track', element: <RouteLoader><TrackRequestPage /></RouteLoader> },
      { path: '/about', element: <RouteLoader><AboutPage /></RouteLoader> },
      { path: '/contact', element: <RouteLoader><ContactPage /></RouteLoader> },
      {
        path: '/faq',
        element: (
          <InfoPage
            badge="FAQ"
            title="Frequently asked questions"
            description="Owner-approved FAQs and service policies are managed from the Admin Knowledge Base and power the built-in internal assistant."
          />
        ),
      },
      { path: '/privacy', element: <RouteLoader><PrivacyPage /></RouteLoader> },
      { path: '/terms', element: <RouteLoader><TermsPage /></RouteLoader> },
      { path: '/admin/login', element: <RouteLoader><AdminLoginPage /></RouteLoader> },
      { path: '/admin/forgot-password', element: <RouteLoader><ForgotPasswordPage /></RouteLoader> },
      { path: '/reset-password', element: <RouteLoader><ResetPasswordPage /></RouteLoader> },
      { path: '/admin', element: protectedLazy(<AdminDashboardPage />) },
      { path: '/admin/products', element: protectedLazy(<AdminProductsPage />) },
      { path: '/admin/operations', element: protectedLazy(<StaffOperationsPage />) },
      { path: '/admin/assistant', element: protectedLazy(<AdminAssistantPage />) },
      { path: '/admin/settings', element: protectedLazy(<AdminSettingsPage />) },
      { path: '/admin/users', element: protectedLazy(<AdminUsersPage />) },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])
