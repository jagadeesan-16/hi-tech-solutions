import { useQuery } from '@tanstack/react-query'
import {
  ArrowLeft,
  Camera,
  Download,
  FileSpreadsheet,
  Loader2,
  Package,
  ShoppingBag,
  Users,
  Wallet,
  Wrench,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { formatPriceINR } from '@/features/catalog/catalog-api'
import { formatStatusLabel } from '@/features/services/services-api'
import { downloadReportCsv, fetchReportsSummary } from './reports-api'

type ReportKind = 'orders' | 'customers' | 'repairs' | 'cctv'

const EXPORTS: Array<{
  kind: ReportKind
  title: string
  description: string
  icon: typeof FileSpreadsheet
}> = [
  {
    kind: 'orders',
    title: 'Orders & Purchased Products',
    description: 'Customer name, phone, address, product, SKU, quantity, INR total, GPay status & UTR.',
    icon: ShoppingBag,
  },
  {
    kind: 'customers',
    title: 'Customer Summary',
    description: 'Unique customers with total orders, verified GPay spend, products bought, repairs & CCTV.',
    icon: Users,
  },
  {
    kind: 'repairs',
    title: 'Repair Tickets',
    description: 'All mobile and laptop repair bookings, customer contact details, issue & status.',
    icon: Wrench,
  },
  {
    kind: 'cctv',
    title: 'CCTV Inquiries',
    description: 'Property type, camera count, site address, customer contact details & status.',
    icon: Camera,
  },
]

export function AdminReportsPage() {
  const [fromDate, setFromDate] = useState('')
  const [toDate, setToDate] = useState('')
  const [paymentStatus, setPaymentStatus] = useState('')
  const [downloading, setDownloading] = useState<ReportKind | null>(null)
  const [exportError, setExportError] = useState<string | null>(null)
  const [exportSuccess, setExportSuccess] = useState<string | null>(null)

  const summaryQuery = useQuery({
    queryKey: ['admin-reports-summary', fromDate, toDate],
    queryFn: ({ signal }) => fetchReportsSummary({ fromDate, toDate }, signal),
    retry: false,
  })

  const handleDownload = async (kind: ReportKind, label: string) => {
    setExportError(null)
    setExportSuccess(null)
    setDownloading(kind)
    try {
      await downloadReportCsv(kind, {
        fromDate,
        toDate,
        paymentStatus: kind === 'orders' ? paymentStatus : undefined,
      })
      setExportSuccess(`Downloaded ${label} (opens directly in Excel or Google Sheets).`)
    } catch (err) {
      setExportError(err instanceof Error ? err.message : 'Download failed.')
    } finally {
      setDownloading(null)
    }
  }

  const data = summaryQuery.data

  return (
    <section className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
      <Link to="/admin" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden="true" />
        Admin Console
      </Link>

      <div className="mt-2 flex flex-wrap items-center gap-2">
        <h1 className="text-3xl font-bold tracking-tight text-foreground">Reports &amp; Downloads</h1>
        <Badge variant="outline">Admin Only</Badge>
      </div>
      <p className="mt-1 text-sm text-muted-foreground">
        View live sales, customers, and service counts — download Excel-ready CSV reports anytime.
      </p>

      {/* Date & payment filters */}
      <Card className="mt-6">
        <CardContent className="grid gap-3 pt-6 sm:grid-cols-4">
          <div className="space-y-1">
            <label htmlFor="rep-from" className="text-xs font-medium text-muted-foreground">From date</label>
            <Input id="rep-from" type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
          </div>
          <div className="space-y-1">
            <label htmlFor="rep-to" className="text-xs font-medium text-muted-foreground">To date</label>
            <Input id="rep-to" type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} />
          </div>
          <div className="space-y-1">
            <label htmlFor="rep-pay" className="text-xs font-medium text-muted-foreground">Orders payment filter</label>
            <select
              id="rep-pay"
              value={paymentStatus}
              onChange={(e) => setPaymentStatus(e.target.value)}
              className="h-9 w-full rounded-md border border-border bg-background px-2.5 text-sm"
            >
              <option value="">All payment statuses</option>
              <option value="VERIFIED">Verified</option>
              <option value="PENDING_VERIFICATION">Pending verification</option>
              <option value="FAILED">Failed</option>
              <option value="REFUNDED">Refunded</option>
            </select>
          </div>
          <div className="flex items-end">
            <Button
              variant="outline"
              className="w-full"
              onClick={() => {
                setFromDate('')
                setToDate('')
                setPaymentStatus('')
              }}
            >
              Clear Filters
            </Button>
          </div>
        </CardContent>
      </Card>

      {exportError ? (
        <p role="alert" className="mt-4 rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {exportError}
        </p>
      ) : null}
      {exportSuccess ? (
        <p role="status" className="mt-4 rounded-md border border-primary/40 bg-accent/30 px-3 py-2 text-sm text-foreground">
          {exportSuccess}
        </p>
      ) : null}

      {/* KPI Summary Cards */}
      {summaryQuery.isLoading ? (
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-24 rounded-xl" />
          ))}
        </div>
      ) : summaryQuery.isError ? (
        <Card className="mt-6 border-destructive/40 bg-destructive/5">
          <CardHeader>
            <CardTitle>Could not load report summary</CardTitle>
            <CardDescription>
              {summaryQuery.error instanceof Error ? summaryQuery.error.message : 'Admin access required.'}
            </CardDescription>
          </CardHeader>
        </Card>
      ) : data ? (
        <>
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Wallet className="size-4 text-primary" aria-hidden="true" />
                  Verified GPay Revenue
                </CardDescription>
                <CardTitle className="text-2xl">{formatPriceINR(data.verified_revenue_paise)}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                {data.verified_orders} verified order(s)
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <ShoppingBag className="size-4 text-primary" aria-hidden="true" />
                  Pending GPay Verification
                </CardDescription>
                <CardTitle className="text-2xl">{formatPriceINR(data.pending_revenue_paise)}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                {data.pending_verification_orders} order(s) awaiting check • {data.total_orders} total
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Users className="size-4 text-primary" aria-hidden="true" />
                  Unique Customers
                </CardDescription>
                <CardTitle className="text-2xl">{data.unique_customers}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Across orders, repairs &amp; CCTV
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Wrench className="size-4 text-primary" aria-hidden="true" />
                  Repair Tickets
                </CardDescription>
                <CardTitle className="text-2xl">{data.total_repairs}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                {data.open_repairs} currently open
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Camera className="size-4 text-primary" aria-hidden="true" />
                  CCTV Inquiries
                </CardDescription>
                <CardTitle className="text-2xl">{data.total_cctv_requests}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                In selected date range
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Package className="size-4 text-primary" aria-hidden="true" />
                  Active Products
                </CardDescription>
                <CardTitle className="text-2xl">{data.total_products}</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                {data.low_stock_products} low-stock item(s)
              </CardContent>
            </Card>
          </div>

          {/* One-click CSV downloads */}
          <h2 className="mt-10 text-xl font-semibold tracking-tight text-foreground">
            Download Reports (CSV / Excel)
          </h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            {EXPORTS.map((exp) => {
              const Icon = exp.icon
              const busy = downloading === exp.kind
              return (
                <Card key={exp.kind} className="card-lift">
                  <CardHeader className="pb-2">
                    <div className="flex items-start justify-between gap-3">
                      <div className="inline-flex size-9 shrink-0 items-center justify-center rounded-md bg-accent text-primary">
                        <Icon className="size-5" aria-hidden="true" />
                      </div>
                      <Button
                        size="sm"
                        disabled={downloading !== null}
                        onClick={() => void handleDownload(exp.kind, exp.title)}
                      >
                        {busy ? (
                          <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                        ) : (
                          <Download className="size-4" aria-hidden="true" />
                        )}
                        <span>Download CSV</span>
                      </Button>
                    </div>
                    <CardTitle className="mt-2 text-base">{exp.title}</CardTitle>
                    <CardDescription>{exp.description}</CardDescription>
                  </CardHeader>
                </Card>
              )
            })}
          </div>

          {/* Top products table */}
          <h2 className="mt-10 text-xl font-semibold tracking-tight text-foreground">
            Top Purchased Products
          </h2>
          {data.top_products.length === 0 ? (
            <p className="mt-3 text-sm text-muted-foreground">No product orders in this date range yet.</p>
          ) : (
            <div className="mt-4 overflow-x-auto rounded-lg border border-border">
              <table className="w-full min-w-[560px] text-left text-sm">
                <thead className="border-b border-border bg-muted/50 text-xs uppercase text-muted-foreground">
                  <tr>
                    <th className="px-4 py-3 font-medium">Product</th>
                    <th className="px-4 py-3 font-medium">SKU</th>
                    <th className="px-4 py-3 font-medium">Units</th>
                    <th className="px-4 py-3 font-medium">Orders</th>
                    <th className="px-4 py-3 font-medium text-right">Order Value</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {data.top_products.map((p) => (
                    <tr key={p.product_sku}>
                      <td className="px-4 py-3 font-medium text-foreground">{p.product_name}</td>
                      <td className="px-4 py-3 font-mono text-xs text-muted-foreground">{p.product_sku}</td>
                      <td className="px-4 py-3">{p.units_sold}</td>
                      <td className="px-4 py-3">{p.orders_count}</td>
                      <td className="px-4 py-3 text-right font-semibold">{formatPriceINR(p.total_paise)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Recent customer orders preview */}
          <h2 className="mt-10 text-xl font-semibold tracking-tight text-foreground">
            Recent Customer Orders
          </h2>
          {data.recent_orders.length === 0 ? (
            <p className="mt-3 text-sm text-muted-foreground">No orders found in this date range yet.</p>
          ) : (
            <div className="mt-4 overflow-x-auto rounded-lg border border-border">
              <table className="w-full min-w-[780px] text-left text-sm">
                <thead className="border-b border-border bg-muted/50 text-xs uppercase text-muted-foreground">
                  <tr>
                    <th className="px-4 py-3 font-medium">Order Ref</th>
                    <th className="px-4 py-3 font-medium">Customer</th>
                    <th className="px-4 py-3 font-medium">Product</th>
                    <th className="px-4 py-3 font-medium">Qty</th>
                    <th className="px-4 py-3 font-medium">Total</th>
                    <th className="px-4 py-3 font-medium">GPay Status</th>
                    <th className="px-4 py-3 font-medium">Date</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {data.recent_orders.map((o) => (
                    <tr key={o.id} className="align-top">
                      <td className="px-4 py-3 font-mono text-xs">{o.order_no}</td>
                      <td className="px-4 py-3">
                        <p className="font-medium text-foreground">{o.customer_name}</p>
                        <p className="text-xs text-muted-foreground">{o.customer_phone}</p>
                      </td>
                      <td className="px-4 py-3">
                        <p className="text-foreground">{o.product_name}</p>
                        <p className="font-mono text-xs text-muted-foreground">{o.product_sku}</p>
                      </td>
                      <td className="px-4 py-3">{o.quantity}</td>
                      <td className="px-4 py-3 font-semibold">{formatPriceINR(o.total_paise)}</td>
                      <td className="px-4 py-3">
                        <Badge
                          variant={
                            o.payment_status === 'VERIFIED'
                              ? 'default'
                              : o.payment_status === 'FAILED'
                                ? 'destructive'
                                : 'secondary'
                          }
                        >
                          {formatStatusLabel(o.payment_status)}
                        </Badge>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs text-muted-foreground">
                        {new Date(o.created_at).toLocaleDateString('en-IN')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      ) : null}
    </section>
  )
}
