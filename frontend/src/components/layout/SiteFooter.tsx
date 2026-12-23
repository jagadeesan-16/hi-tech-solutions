import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchPublicSettings } from '@/features/settings/settings-api'
import { BrandLogo } from './BrandLogo'

export function SiteFooter() {
  const { data: settings } = useQuery({
    queryKey: ['public-settings'],
    queryFn: ({ signal }) => fetchPublicSettings(signal),
    retry: false,
  })

  return (
    <footer className="border-t border-border bg-muted/40">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 sm:px-6 md:grid-cols-3">
        <div>
          <Link to="/" className="inline-flex rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
            <BrandLogo size="md" />
          </Link>
          <p className="mt-2 max-w-xs text-sm text-muted-foreground">
            Mobile accessories, tempered glass, audio gear, mobile and laptop
            repairs, and CCTV installation and quotations.
          </p>
          <p className="mt-2 text-xs text-muted-foreground">
            {settings?.working_hours ?? '16 hours daily'} • GPay Only
            {settings?.phone ? ` • ${settings.phone}` : ''}
          </p>
        </div>

        <div>
          <h2 className="text-sm font-semibold text-foreground">Explore</h2>
          <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
            <li>
              <Link className="hover:text-foreground hover:underline" to="/shop">
                Product Catalog
              </Link>
            </li>
            <li>
              <Link className="hover:text-foreground hover:underline" to="/services">
                Repair &amp; CCTV Services
              </Link>
            </li>
            <li>
              <Link className="hover:text-foreground hover:underline" to="/request-quotation">
                Request Quotation
              </Link>
            </li>
            <li>
              <Link className="hover:text-foreground hover:underline" to="/faq">
                FAQ
              </Link>
            </li>
          </ul>
        </div>

        <div>
          <h2 className="text-sm font-semibold text-foreground">Business Info</h2>
          <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
            <li>
              <Link className="hover:text-foreground hover:underline" to="/about">
                About
              </Link>
            </li>
            <li>
              <Link className="hover:text-foreground hover:underline" to="/contact">
                Contact
              </Link>
            </li>
            <li>
              <Link className="hover:text-foreground hover:underline" to="/privacy">
                Privacy Notice
              </Link>
            </li>
            <li>
              <Link className="hover:text-foreground hover:underline" to="/terms">
                Terms
              </Link>
            </li>
            <li>
              <Link className="hover:text-foreground hover:underline" to="/admin/login">
                Admin Login
              </Link>
            </li>
          </ul>
        </div>
      </div>

      <div className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-4 text-xs text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p>HI-Tech Solutions — Development preview. Unconfirmed contact, GST, and policy details are withheld until owner approval.</p>
        </div>
      </div>
    </footer>
  )
}
