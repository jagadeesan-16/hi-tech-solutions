import { lazy, Suspense, type ReactNode } from 'react'
import { Skeleton } from '@/components/ui/skeleton'
import { withChunkReload } from './lazy-with-reload'

// Code-split secondary public and admin routes to keep the initial mobile bundle fast.
export const ShopPage = lazy(() =>
  withChunkReload(() => import('@/features/catalog/ShopPage').then((m) => ({ default: m.ShopPage })))
)
export const ProductDetailPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/catalog/ProductDetailPage').then((m) => ({ default: m.ProductDetailPage }))
  )
)
export const ServicesPage = lazy(() =>
  withChunkReload(() => import('@/routes/ServicesPage').then((m) => ({ default: m.ServicesPage })))
)
export const BookRepairPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/services/BookRepairPage').then((m) => ({ default: m.BookRepairPage }))
  )
)
export const RequestQuotationPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/services/RequestQuotationPage').then((m) => ({
      default: m.RequestQuotationPage,
    }))
  )
)
export const TrackRequestPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/services/TrackRequestPage').then((m) => ({ default: m.TrackRequestPage }))
  )
)
export const ContactPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/settings/DynamicPublicPages').then((m) => ({ default: m.ContactPage }))
  )
)
export const AboutPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/settings/DynamicPublicPages').then((m) => ({ default: m.AboutPage }))
  )
)
export const PrivacyPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/settings/DynamicPublicPages').then((m) => ({ default: m.PrivacyPage }))
  )
)
export const TermsPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/settings/DynamicPublicPages').then((m) => ({ default: m.TermsPage }))
  )
)

export const AdminLoginPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/auth/AdminLoginPage').then((m) => ({ default: m.AdminLoginPage }))
  )
)
export const ForgotPasswordPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/auth/ForgotPasswordPage').then((m) => ({ default: m.ForgotPasswordPage }))
  )
)
export const ResetPasswordPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/auth/ResetPasswordPage').then((m) => ({ default: m.ResetPasswordPage }))
  )
)
export const AdminDashboardPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/auth/AdminDashboardPage').then((m) => ({ default: m.AdminDashboardPage }))
  )
)
export const AdminProductsPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/catalog/AdminProductsPage').then((m) => ({ default: m.AdminProductsPage }))
  )
)
export const StaffOperationsPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/services/StaffOperationsPage').then((m) => ({
      default: m.StaffOperationsPage,
    }))
  )
)
export const AdminAssistantPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/admin/AdminAssistantPage').then((m) => ({ default: m.AdminAssistantPage }))
  )
)
export const AdminSettingsPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/settings/AdminSettingsPage').then((m) => ({ default: m.AdminSettingsPage }))
  )
)
export const AdminUsersPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/auth/AdminUsersPage').then((m) => ({ default: m.AdminUsersPage }))
  )
)
export const AdminReportsPage = lazy(() =>
  withChunkReload(() =>
    import('@/features/reports/AdminReportsPage').then((m) => ({ default: m.AdminReportsPage }))
  )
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
