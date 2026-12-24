import { lazy, Suspense, type ReactNode } from 'react'
import { Skeleton } from '@/components/ui/skeleton'

// Code-split secondary public and admin routes to keep the initial mobile bundle fast.
export const ShopPage = lazy(() =>
  import('@/features/catalog/ShopPage').then((m) => ({ default: m.ShopPage }))
)
export const ProductDetailPage = lazy(() =>
  import('@/features/catalog/ProductDetailPage').then((m) => ({ default: m.ProductDetailPage }))
)
export const ServicesPage = lazy(() =>
  import('@/routes/ServicesPage').then((m) => ({ default: m.ServicesPage }))
)
export const BookRepairPage = lazy(() =>
  import('@/features/services/BookRepairPage').then((m) => ({ default: m.BookRepairPage }))
)
export const RequestQuotationPage = lazy(() =>
  import('@/features/services/RequestQuotationPage').then((m) => ({
    default: m.RequestQuotationPage,
  }))
)
export const TrackRequestPage = lazy(() =>
  import('@/features/services/TrackRequestPage').then((m) => ({ default: m.TrackRequestPage }))
)
export const ContactPage = lazy(() =>
  import('@/features/settings/DynamicPublicPages').then((m) => ({ default: m.ContactPage }))
)
export const AboutPage = lazy(() =>
  import('@/features/settings/DynamicPublicPages').then((m) => ({ default: m.AboutPage }))
)
export const PrivacyPage = lazy(() =>
  import('@/features/settings/DynamicPublicPages').then((m) => ({ default: m.PrivacyPage }))
)
export const TermsPage = lazy(() =>
  import('@/features/settings/DynamicPublicPages').then((m) => ({ default: m.TermsPage }))
)

export const AdminLoginPage = lazy(() =>
  import('@/features/auth/AdminLoginPage').then((m) => ({ default: m.AdminLoginPage }))
)
export const ForgotPasswordPage = lazy(() =>
  import('@/features/auth/ForgotPasswordPage').then((m) => ({ default: m.ForgotPasswordPage }))
)
export const ResetPasswordPage = lazy(() =>
  import('@/features/auth/ResetPasswordPage').then((m) => ({ default: m.ResetPasswordPage }))
)
export const AdminDashboardPage = lazy(() =>
  import('@/features/auth/AdminDashboardPage').then((m) => ({ default: m.AdminDashboardPage }))
)
export const AdminProductsPage = lazy(() =>
  import('@/features/catalog/AdminProductsPage').then((m) => ({ default: m.AdminProductsPage }))
)
export const StaffOperationsPage = lazy(() =>
  import('@/features/services/StaffOperationsPage').then((m) => ({
    default: m.StaffOperationsPage,
  }))
)
export const AdminAssistantPage = lazy(() =>
  import('@/features/admin/AdminAssistantPage').then((m) => ({ default: m.AdminAssistantPage }))
)
export const AdminSettingsPage = lazy(() =>
  import('@/features/settings/AdminSettingsPage').then((m) => ({ default: m.AdminSettingsPage }))
)
export const AdminUsersPage = lazy(() =>
  import('@/features/auth/AdminUsersPage').then((m) => ({ default: m.AdminUsersPage }))
)
export const AdminReportsPage = lazy(() =>
  import('@/features/reports/AdminReportsPage').then((m) => ({ default: m.AdminReportsPage }))
)

export function RouteLoader({ children }: { children: ReactNode }) {
  return (
    <Suspense
      fallback={
        <section className="mx-auto max-w-5xl px-4 py-12 sm:px-6" aria-busy="true">
          <Skeleton className="h-8 w-48" />
          <Skeleton className="mt-4 h-64 w-full rounded-xl" />
        </section>
      }
    >
      {children}
    </Suspense>
  )
}
