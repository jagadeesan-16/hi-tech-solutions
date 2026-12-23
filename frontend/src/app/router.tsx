import { createBrowserRouter } from 'react-router-dom'
import { MainLayout } from '@/components/layout/MainLayout'
import { AdminAssistantPage } from '@/features/admin/AdminAssistantPage'
import { AdminDashboardPage } from '@/features/auth/AdminDashboardPage'
import { AdminLoginPage } from '@/features/auth/AdminLoginPage'
import { ForgotPasswordPage } from '@/features/auth/ForgotPasswordPage'
import { ProtectedRoute } from '@/features/auth/ProtectedRoute'
import { ResetPasswordPage } from '@/features/auth/ResetPasswordPage'
import { AdminProductsPage } from '@/features/catalog/AdminProductsPage'
import { ProductDetailPage } from '@/features/catalog/ProductDetailPage'
import { ShopPage } from '@/features/catalog/ShopPage'
import { BookRepairPage } from '@/features/services/BookRepairPage'
import { RequestQuotationPage } from '@/features/services/RequestQuotationPage'
import { StaffOperationsPage } from '@/features/services/StaffOperationsPage'
import { TrackRequestPage } from '@/features/services/TrackRequestPage'
import { AdminSettingsPage } from '@/features/settings/AdminSettingsPage'
import {
  AboutPage,
  ContactPage,
  PrivacyPage,
  TermsPage,
} from '@/features/settings/DynamicPublicPages'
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
      { path: '/book-service', element: <BookRepairPage /> },
      { path: '/request-quotation', element: <RequestQuotationPage /> },
      { path: '/track', element: <TrackRequestPage /> },
      { path: '/about', element: <AboutPage /> },
      { path: '/contact', element: <ContactPage /> },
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
      { path: '/privacy', element: <PrivacyPage /> },
      { path: '/terms', element: <TermsPage /> },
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
      {
        path: '/admin/operations',
        element: (
          <ProtectedRoute>
            <StaffOperationsPage />
          </ProtectedRoute>
        ),
      },
      {
        path: '/admin/assistant',
        element: (
          <ProtectedRoute>
            <AdminAssistantPage />
          </ProtectedRoute>
        ),
      },
      {
        path: '/admin/settings',
        element: (
          <ProtectedRoute>
            <AdminSettingsPage />
          </ProtectedRoute>
        ),
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])
