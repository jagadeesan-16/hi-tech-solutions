import { useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { LogOut, Menu, Shield, Wrench } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/features/auth/auth-context'
import { OrderBagDrawer } from '@/features/catalog/OrderBagDrawer'
import { BrandLogo } from './BrandLogo'
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from '@/components/ui/sheet'

const NAV_ITEMS = [
  { to: '/', label: 'Home', end: true },
  { to: '/shop', label: 'Shop' },
  { to: '/services', label: 'Services' },
  { to: '/request-quotation', label: 'Quotation' },
  { to: '/track', label: 'Track' },
  { to: '/contact', label: 'Contact' },
]

export function SiteHeader() {
  const [open, setOpen] = useState(false)
  const { user, signOut } = useAuth()

  return (
    <header className="sticky top-0 z-40 border-b border-border/80 bg-background shadow-[0_1px_12px_-6px_oklch(0.2_0.02_160/12%)] lg:bg-background/92 lg:backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
        <Link
          to="/"
          className="shrink-0 whitespace-nowrap rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <BrandLogo size="md" />
        </Link>

        <nav aria-label="Main navigation" className="hidden items-center gap-1 lg:flex">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `nav-link-animated shrink-0 whitespace-nowrap rounded-md px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                  isActive
                    ? 'text-foreground'
                    : 'text-muted-foreground hover:text-foreground'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
          <OrderBagDrawer variant="nav" />
        </nav>

        <div className="flex shrink-0 items-center gap-2">
          <div className="lg:hidden">
            <OrderBagDrawer variant="mobile" />
          </div>
          {user ? (
            <>
              <Link
                to="/admin"
                className="btn-modern hidden shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border border-border bg-background px-3 py-1.5 text-sm font-medium text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring lg:inline-flex"
              >
                <Shield className="size-3.5 text-primary" aria-hidden="true" />
                <span>Admin</span>
              </Link>
              <Button
                variant="ghost"
                size="sm"
                className="hidden shrink-0 whitespace-nowrap rounded-full lg:inline-flex"
                onClick={() => void signOut('manual')}
              >
                <LogOut className="size-3.5" aria-hidden="true" />
                <span>Sign out</span>
              </Button>
            </>
          ) : null}

          <Link
            to="/book-service"
            className="btn-modern btn-modern-primary hidden shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full px-4 py-2 text-sm font-semibold text-primary-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:inline-flex"
          >
            <Wrench className="size-3.5" aria-hidden="true" />
            <span>Book Repair</span>
          </Link>

          <Sheet open={open} onOpenChange={setOpen}>
            <SheetTrigger
              render={
                <Button
                  variant="outline"
                  size="icon"
                  className="lg:hidden"
                  aria-label="Open navigation menu"
                />
              }
            >
              <Menu className="size-5" aria-hidden="true" />
            </SheetTrigger>
            <SheetContent side="right" className="w-72">
              <SheetHeader>
                <SheetTitle>
                  <BrandLogo size="sm" />
                </SheetTitle>
              </SheetHeader>
              <nav aria-label="Mobile navigation" className="mt-4 flex flex-col gap-1 px-4">
                {NAV_ITEMS.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    onClick={() => setOpen(false)}
                    className={({ isActive }) =>
                      `rounded-md px-3 py-2.5 text-sm font-medium transition-colors ${
                        isActive
                          ? 'bg-accent text-accent-foreground'
                          : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                      }`
                    }
                  >
                    {item.label}
                  </NavLink>
                ))}
                <NavLink
                  to="/book-service"
                  onClick={() => setOpen(false)}
                  className="btn-modern btn-modern-primary mt-2 inline-flex items-center justify-center gap-1.5 rounded-full px-4 py-2.5 text-sm font-semibold text-primary-foreground"
                >
                  <Wrench className="size-4" aria-hidden="true" />
                  <span>Book Repair</span>
                </NavLink>
                {user ? (
                  <div className="mt-3 border-t border-border pt-3">
                    <div className="flex flex-col gap-1">
                      <NavLink
                        to="/admin"
                        onClick={() => setOpen(false)}
                        className="rounded-md px-3 py-2.5 text-sm font-medium text-foreground hover:bg-muted"
                      >
                        Admin Console
                      </NavLink>
                      <button
                        type="button"
                        onClick={() => {
                          setOpen(false)
                          void signOut('manual')
                        }}
                        className="rounded-md px-3 py-2.5 text-left text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground"
                      >
                        Sign out
                      </button>
                    </div>
                  </div>
                ) : null}
              </nav>
            </SheetContent>
          </Sheet>
        </div>
      </div>
    </header>
  )
}
