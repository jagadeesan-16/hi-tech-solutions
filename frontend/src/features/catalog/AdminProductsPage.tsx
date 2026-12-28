import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Archive,
  ArrowLeft,
  CheckCircle2,
  Copy,
  Download,
  ImageOff,
  ImagePlus,
  Loader2,
  Package,
  Pencil,
  Plus,
  Sparkles,
  Trash2,
  Upload,
} from 'lucide-react'
import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import {
  adjustAdminInventory,
  archiveAdminProduct,
  bulkImportAdminProducts,
  createAdminCategory,
  createAdminProduct,
  deleteAdminProductImage,
  duplicateAdminProduct,
  fetchAdminCategories,
  fetchAdminProducts,
  formatPriceINR,
  optimizeAdminProductImages,
  resolveImageUrl,
  rupeesToPaise,
  updateAdminProduct,
  uploadAdminProductImage,
  type AdminProduct,
  type BulkImportResponse,
} from './catalog-api'
import {
  downloadProductTemplateCsv,
  parseProductsCsv,
  type ParsedBulkRow,
} from './csv-import'
import { compressProductImage, formatBytesCompact } from './image-compress'

interface ProductFormState {
  name: string
  sku: string
  category_id: string
  price_rupees: string
  stock_quantity: string
  compatibility: string
  description: string
  track_inventory: boolean
  is_published: boolean
  is_featured: boolean
}

const EMPTY_FORM: ProductFormState = {
  name: '',
  sku: '',
  category_id: '',
  price_rupees: '',
  stock_quantity: '0',
  compatibility: '',
  description: '',
  track_inventory: true,
  is_published: false,
  is_featured: false,
}

export function AdminProductsPage() {
  const queryClient = useQueryClient()
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const csvInputRef = useRef<HTMLInputElement | null>(null)

  const [newCategoryName, setNewCategoryName] = useState('')
  const [catFeedback, setCatFeedback] = useState<string | null>(null)

  const [productFilter, setProductFilter] = useState<'all' | 'missing_photos'>('all')
  const [optimizing, setOptimizing] = useState(false)
  const [optimizeStatus, setOptimizeStatus] = useState<string | null>(null)

  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingProduct, setEditingProduct] = useState<AdminProduct | null>(null)
  const [form, setForm] = useState<ProductFormState>(EMPTY_FORM)
  const [formError, setFormError] = useState<string | null>(null)
  const [imageError, setImageError] = useState<string | null>(null)
  const [imageNotice, setImageNotice] = useState<string | null>(null)
  const [uploadingImage, setUploadingImage] = useState(false)

  const [bulkOpen, setBulkOpen] = useState(false)
  const [bulkFileName, setBulkFileName] = useState<string | null>(null)
  const [bulkHeaderError, setBulkHeaderError] = useState<string | null>(null)
  const [bulkRows, setBulkRows] = useState<ParsedBulkRow[]>([])
  const [bulkResult, setBulkResult] = useState<BulkImportResponse | null>(null)
  const [bulkError, setBulkError] = useState<string | null>(null)

  const [duplicateTarget, setDuplicateTarget] = useState<AdminProduct | null>(null)
  const [dupName, setDupName] = useState('')
  const [dupSku, setDupSku] = useState('')
  const [dupPrice, setDupPrice] = useState('')
  const [dupStock, setDupStock] = useState('0')
  const [dupCopyImage, setDupCopyImage] = useState(true)
  const [dupPublished, setDupPublished] = useState(false)
  const [dupError, setDupError] = useState<string | null>(null)

  const [stockTarget, setStockTarget] = useState<AdminProduct | null>(null)
  const [stockDelta, setStockDelta] = useState('')
  const [stockReason, setStockReason] = useState('')
  const [stockError, setStockError] = useState<string | null>(null)

  const categoriesQuery = useQuery({
    queryKey: ['admin-categories'],
    queryFn: ({ signal }) => fetchAdminCategories(signal),
  })

  const productsQuery = useQuery({
    queryKey: ['admin-products'],
    queryFn: ({ signal }) => fetchAdminProducts({ limit: 100, offset: 0 }, signal),
  })

  const allProducts = productsQuery.data?.items ?? []
  const missingPhotoProducts = allProducts.filter((p) => p.images.length === 0)
  const largePhotoCount = allProducts.reduce(
    (sum, p) => sum + p.images.filter((img) => img.size_bytes >= 250_000).length,
    0
  )
  const visibleProducts =
    productFilter === 'missing_photos' ? missingPhotoProducts : allProducts
  const validBulkRows = bulkRows.filter((r) => !r.error && r.price_paise !== null)
  const invalidBulkCount = bulkRows.length - validBulkRows.length

  const invalidateCatalog = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ['admin-products'] }),
      queryClient.invalidateQueries({ queryKey: ['admin-categories'] }),
      queryClient.invalidateQueries({ queryKey: ['public-products'] }),
      queryClient.invalidateQueries({ queryKey: ['public-categories'] }),
    ])
  }

  const createCategoryMut = useMutation({
    mutationFn: (name: string) => createAdminCategory({ name }),
    onSuccess: async () => {
      setNewCategoryName('')
      setCatFeedback('Category created.')
      await invalidateCatalog()
    },
    onError: (err) => setCatFeedback(err instanceof Error ? err.message : 'Failed to create category.'),
  })

  const saveProductMut = useMutation({
    mutationFn: async () => {
      const pricePaise = rupeesToPaise(form.price_rupees)
      if (pricePaise === null) {
        throw new Error('Enter a valid price in INR (e.g., 499 or 499.50).')
      }
      if (!form.name.trim() || !form.sku.trim()) {
        throw new Error('Product name and SKU are required.')
      }

      if (editingProduct) {
        return updateAdminProduct(editingProduct.id, {
          name: form.name.trim(),
          sku: form.sku.trim(),
          category_id: form.category_id || null,
          price_paise: pricePaise,
          compatibility: form.compatibility.trim() || null,
          description: form.description.trim() || null,
          track_inventory: form.track_inventory,
          is_published: form.is_published,
          is_featured: form.is_featured,
        })
      }

      const qty = Number(form.stock_quantity)
      if (!Number.isInteger(qty) || qty < 0) {
        throw new Error('Initial stock must be a whole number (0 or greater).')
      }

      return createAdminProduct({
        name: form.name.trim(),
        sku: form.sku.trim(),
        category_id: form.category_id || null,
        price_paise: pricePaise,
        stock_quantity: qty,
        compatibility: form.compatibility.trim() || null,
        description: form.description.trim() || null,
        track_inventory: form.track_inventory,
        is_published: form.is_published,
        is_featured: form.is_featured,
      })
    },
    onSuccess: async (saved) => {
      setFormError(null)
      await invalidateCatalog()
      setEditingProduct(saved)
      if (editingProduct) {
        setDialogOpen(false)
      }
    },
    onError: (err) => setFormError(err instanceof Error ? err.message : 'Could not save product.'),
  })

  const archiveMut = useMutation({
    mutationFn: (productId: string) => archiveAdminProduct(productId),
    onSuccess: () => void invalidateCatalog(),
  })

  const stockMut = useMutation({
    mutationFn: async () => {
      if (!stockTarget) throw new Error('No product selected.')
      const delta = Number(stockDelta)
      if (!Number.isInteger(delta) || delta === 0) {
        throw new Error('Enter a non-zero whole number (e.g., 5 or -2).')
      }
      if (stockReason.trim().length < 3) {
        throw new Error('Provide a short reason (at least 3 characters).')
      }
      return adjustAdminInventory({
        product_id: stockTarget.id,
        delta_quantity: delta,
        reason: stockReason.trim(),
      })
    },
    onSuccess: async () => {
      setStockError(null)
      setStockTarget(null)
      setStockDelta('')
      setStockReason('')
      await invalidateCatalog()
    },
    onError: (err) => setStockError(err instanceof Error ? err.message : 'Adjustment failed.'),
  })

  const bulkImportMut = useMutation({
    mutationFn: async () => {
      if (validBulkRows.length === 0) {
        throw new Error('No valid products to import yet.')
      }
      return bulkImportAdminProducts(
        validBulkRows.map((row) => ({
          name: row.name,
          category_name: row.category_name,
          sku: row.sku,
          price_paise: row.price_paise as number,
          stock_quantity: row.stock_quantity,
          compatibility: row.compatibility,
          description: row.description,
          is_published: row.is_published,
        }))
      )
    },
    onSuccess: async (result) => {
      setBulkError(null)
      setBulkResult(result)
      await invalidateCatalog()
    },
    onError: (err) => setBulkError(err instanceof Error ? err.message : 'Bulk import failed.'),
  })

  const duplicateMut = useMutation({
    mutationFn: async () => {
      if (!duplicateTarget) throw new Error('No product selected.')
      if (dupName.trim().length < 2) {
        throw new Error('Enter a new product name (at least 2 characters).')
      }
      const pricePaise = rupeesToPaise(dupPrice)
      if (pricePaise === null) {
        throw new Error('Enter a valid price in INR (e.g., 499 or 499.50).')
      }
      const qty = Number(dupStock)
      if (!Number.isInteger(qty) || qty < 0) {
        throw new Error('Initial stock must be a whole number (0 or greater).')
      }
      return duplicateAdminProduct(duplicateTarget.id, {
        name: dupName.trim(),
        sku: dupSku.trim() || null,
        price_paise: pricePaise,
        stock_quantity: qty,
        copy_image: dupCopyImage && duplicateTarget.images.length > 0,
        is_published: dupPublished,
      })
    },
    onSuccess: async () => {
      setDupError(null)
      setDuplicateTarget(null)
      await invalidateCatalog()
    },
    onError: (err) => setDupError(err instanceof Error ? err.message : 'Could not duplicate product.'),
  })

  const openCreate = () => {
    setEditingProduct(null)
    setForm(EMPTY_FORM)
    setFormError(null)
    setImageError(null)
    setImageNotice(null)
    setDialogOpen(true)
  }

  const openEdit = (p: AdminProduct) => {
    setEditingProduct(p)
    setForm({
      name: p.name,
      sku: p.sku,
      category_id: p.category?.id ?? '',
      price_rupees: (p.price_paise / 100).toFixed(2),
      stock_quantity: String(p.stock_quantity),
      compatibility: p.compatibility ?? '',
      description: p.description ?? '',
      track_inventory: p.track_inventory,
      is_published: p.is_published,
      is_featured: p.is_featured,
    })
    setFormError(null)
    setImageError(null)
    setImageNotice(null)
    setDialogOpen(true)
  }

  const openDuplicate = (p: AdminProduct) => {
    setDuplicateTarget(p)
    setDupName(`${p.name} (Copy)`)
    setDupSku('')
    setDupPrice((p.price_paise / 100).toFixed(2))
    setDupStock('0')
    setDupCopyImage(p.images.length > 0)
    setDupPublished(false)
    setDupError(null)
  }

  const openBulkImport = () => {
    setBulkFileName(null)
    setBulkHeaderError(null)
    setBulkRows([])
    setBulkResult(null)
    setBulkError(null)
    setBulkOpen(true)
  }

  const handleOptimizeAllPhotos = async () => {
    setOptimizing(true)
    setOptimizeStatus('Optimizing large photos one at a time for stability…')
    let totalOptimized = 0
    let totalSaved = 0
    try {
      for (let round = 0; round < 120; round++) {
        const res = await optimizeAdminProductImages({ batch_size: 1, min_bytes: 250_000 })
        totalOptimized += res.optimized_count
        totalSaved += res.saved_bytes
        if (res.remaining_count === 0) {
          setOptimizeStatus(
            totalOptimized > 0
              ? `Done! Optimized ${totalOptimized} photo(s) and saved ${formatBytesCompact(totalSaved)}.`
              : 'All product photos are already optimized.'
          )
          break
        }
        if (res.optimized_count === 0 && res.skipped_count === 0) {
          break
        }
        setOptimizeStatus(
          `Optimized ${totalOptimized} photo(s) (saved ${formatBytesCompact(totalSaved)}, ${res.remaining_count} left)…`
        )
      }
      await invalidateCatalog()
    } catch (err) {
      setOptimizeStatus(
        `${err instanceof Error ? err.message : 'Optimization paused.'} (${totalOptimized} saved so far — click again to continue.)`
      )
      await invalidateCatalog()
    } finally {
      setOptimizing(false)
    }
  }

  const handleCsvSelect = async (file: File | undefined) => {
    if (!file) return
    setBulkResult(null)
    setBulkError(null)
    setBulkFileName(file.name)
    if (file.size > 1_048_576) {
      setBulkHeaderError('CSV file is too large (max 1 MB). Split into smaller files and try again.')
      setBulkRows([])
      if (csvInputRef.current) csvInputRef.current.value = ''
      return
    }
    try {
      const text = await file.text()
      const { rows, headerError } = parseProductsCsv(text)
      setBulkHeaderError(headerError)
      setBulkRows(rows)
    } catch {
      setBulkHeaderError('Could not read this file. Save it as a CSV file and try again.')
      setBulkRows([])
    } finally {
      if (csvInputRef.current) csvInputRef.current.value = ''
    }
  }

  const handleImageUpload = async (file: File | undefined) => {
    if (!file || !editingProduct) return
    setImageError(null)
    setImageNotice(null)
    setUploadingImage(true)
    try {
      const optimized = await compressProductImage(file)
      const uploaded = await uploadAdminProductImage(editingProduct.id, optimized, editingProduct.name)
      setEditingProduct({
        ...editingProduct,
        images: [...editingProduct.images, uploaded],
      })
      if (optimized.size < file.size) {
        setImageNotice(
          `Optimized from ${formatBytesCompact(file.size)} to ${formatBytesCompact(optimized.size)}.`
        )
      }
      await invalidateCatalog()
    } catch (err) {
      setImageError(err instanceof Error ? err.message : 'Image upload failed.')
    } finally {
      setUploadingImage(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  const handleImageDelete = async (imageId: string) => {
    if (!editingProduct) return
    setImageError(null)
    try {
      await deleteAdminProductImage(editingProduct.id, imageId)
      setEditingProduct({
        ...editingProduct,
        images: editingProduct.images.filter((i) => i.id !== imageId),
      })
      await invalidateCatalog()
    } catch (err) {
      setImageError(err instanceof Error ? err.message : 'Could not remove image.')
    }
  }

  return (
    <section className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link
            to="/admin"
            className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="size-4" aria-hidden="true" />
            Admin Console
          </Link>
          <h1 className="mt-2 text-3xl font-bold tracking-tight text-foreground">
            Products &amp; Images
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage catalog details, prices, stock adjustments, and product photos.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={openBulkImport}>
            <Upload className="size-4" aria-hidden="true" />
            Bulk Import CSV
          </Button>
          <Button onClick={openCreate}>
            <Plus className="size-4" aria-hidden="true" />
            Add Product
          </Button>
        </div>
      </div>

      {/* Categories card */}
      <Card className="mt-8">
        <CardHeader>
          <CardTitle className="text-lg">Categories</CardTitle>
          <CardDescription>Create categories before assigning products.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {categoriesQuery.data?.map((cat) => (
              <Badge key={cat.id} variant={cat.is_active ? 'secondary' : 'outline'}>
                {cat.name}
              </Badge>
            ))}
            {categoriesQuery.data?.length === 0 ? (
              <p className="text-xs text-muted-foreground">No categories yet.</p>
            ) : null}
          </div>

          <form
            className="flex flex-wrap gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              if (newCategoryName.trim().length < 2) return
              setCatFeedback(null)
              createCategoryMut.mutate(newCategoryName.trim())
            }}
          >
            <Input
              placeholder="New category name (e.g., Chargers, Cases)"
              aria-label="New category name"
              className="max-w-xs"
              value={newCategoryName}
              onChange={(e) => setNewCategoryName(e.target.value)}
            />
            <Button
              type="submit"
              variant="outline"
              disabled={createCategoryMut.isPending || newCategoryName.trim().length < 2}
            >
              Add Category
            </Button>
            {catFeedback ? (
              <span className="self-center text-xs text-muted-foreground">{catFeedback}</span>
            ) : null}
          </form>
        </CardContent>
      </Card>

      {/* Products table */}
      <Card className="mt-6">
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3 space-y-0">
          <CardTitle className="text-lg">
            {productFilter === 'missing_photos' ? 'Missing Photos' : 'All Products'}
          </CardTitle>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Filter products">
            {largePhotoCount > 0 || optimizing ? (
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={optimizing}
                onClick={() => void handleOptimizeAllPhotos()}
              >
                {optimizing ? (
                  <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <Sparkles className="size-3.5" aria-hidden="true" />
                )}
                {optimizing ? 'Optimizing…' : `Optimize Large Photos (${largePhotoCount})`}
              </Button>
            ) : null}
            <Button
              type="button"
              size="sm"
              variant={productFilter === 'all' ? 'default' : 'outline'}
              onClick={() => setProductFilter('all')}
            >
              All Products ({allProducts.length})
            </Button>
            <Button
              type="button"
              size="sm"
              variant={productFilter === 'missing_photos' ? 'default' : 'outline'}
              onClick={() => setProductFilter('missing_photos')}
            >
              <ImageOff className="size-3.5" aria-hidden="true" />
              Missing Photos ({missingPhotoProducts.length})
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          {optimizeStatus ? (
            <p
              role="status"
              className="mb-4 rounded-md border border-emerald-200 bg-emerald-50/70 px-3 py-2 text-xs text-emerald-950"
            >
              {optimizeStatus}
            </p>
          ) : null}
          {productsQuery.isLoading ? (
            <Skeleton className="h-40 w-full rounded-md" />
          ) : productsQuery.isError ? (
            <p className="text-sm text-destructive">
              Could not load products. Confirm your account has Admin access.
            </p>
          ) : allProducts.length === 0 ? (
            <div className="flex flex-col items-center py-10 text-center">
              <Package className="size-8 text-muted-foreground" aria-hidden="true" />
              <p className="mt-2 text-sm text-muted-foreground">
                No products yet. Click <strong>Add Product</strong> or <strong>Bulk Import CSV</strong> to get started.
              </p>
            </div>
          ) : visibleProducts.length === 0 ? (
            <div className="flex flex-col items-center py-10 text-center">
              <CheckCircle2 className="size-8 text-emerald-600" aria-hidden="true" />
              <p className="mt-2 text-sm font-medium text-foreground">
                Every product has a photo!
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                Switch back to <strong>All Products</strong> to view your full catalog.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Product</TableHead>
                    <TableHead>SKU</TableHead>
                    <TableHead>Price</TableHead>
                    <TableHead>Stock</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {visibleProducts.map((p) => (
                    <TableRow key={p.id}>
                      <TableCell>
                        <div className="flex items-center gap-3">
                          {p.images[0] ? (
                            <img
                              src={resolveImageUrl(p.images[0].url)}
                              alt={p.images[0].alt_text ?? p.name}
                              width={40}
                              height={40}
                              loading="lazy"
                              decoding="async"
                              className="size-10 rounded-md border border-border object-cover"
                            />
                          ) : (
                            <div className="flex size-10 items-center justify-center rounded-md border border-border bg-muted text-muted-foreground">
                              <Package className="size-4" aria-hidden="true" />
                            </div>
                          )}
                          <div>
                            <p className="font-medium text-foreground">{p.name}</p>
                            <p className="text-xs text-muted-foreground">
                              {p.category?.name ?? 'Uncategorized'}
                            </p>
                          </div>
                        </div>
                      </TableCell>
                      <TableCell className="font-mono text-xs">{p.sku}</TableCell>
                      <TableCell>{formatPriceINR(p.price_paise)}</TableCell>
                      <TableCell>
                        {p.track_inventory ? `${p.available_quantity} / ${p.stock_quantity}` : 'Untracked'}
                      </TableCell>
                      <TableCell>
                        <div className="flex flex-wrap gap-1">
                          {p.is_archived ? (
                            <Badge variant="outline">Archived</Badge>
                          ) : p.is_published ? (
                            <Badge>Published</Badge>
                          ) : (
                            <Badge variant="secondary">Draft</Badge>
                          )}
                          {p.is_featured ? <Badge variant="outline">Featured</Badge> : null}
                        </div>
                      </TableCell>
                      <TableCell className="text-right">
                        <div className="flex justify-end gap-1">
                          <Button variant="outline" size="sm" onClick={() => openEdit(p)}>
                            <Pencil className="size-3.5" aria-hidden="true" />
                            Edit
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            aria-label={`Duplicate ${p.name}`}
                            onClick={() => openDuplicate(p)}
                          >
                            <Copy className="size-3.5" aria-hidden="true" />
                            Duplicate
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => {
                              setStockTarget(p)
                              setStockDelta('')
                              setStockReason('')
                              setStockError(null)
                            }}
                          >
                            Stock
                          </Button>
                          {!p.is_archived ? (
                            <Button
                              variant="ghost"
                              size="sm"
                              aria-label={`Archive ${p.name}`}
                              onClick={() => archiveMut.mutate(p.id)}
                            >
                              <Archive className="size-3.5" aria-hidden="true" />
                            </Button>
                          ) : null}
                        </div>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Create / Edit Product + Image Upload Dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto">
          <DialogHeader>
            <DialogTitle>{editingProduct ? 'Edit Product & Images' : 'Add Product'}</DialogTitle>
            <DialogDescription>
              {editingProduct
                ? 'Update product details or add photos. Large phone photos are automatically resized for fast loading.'
                : 'Save product details first, then upload photos right in this dialog.'}
            </DialogDescription>
          </DialogHeader>

          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault()
              setFormError(null)
              saveProductMut.mutate()
            }}
          >
            {formError ? (
              <p role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {formError}
              </p>
            ) : null}

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor="p-name" className="text-xs font-medium">Name *</label>
                <Input
                  id="p-name"
                  required
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="p-sku" className="text-xs font-medium">SKU *</label>
                <Input
                  id="p-sku"
                  required
                  value={form.sku}
                  onChange={(e) => setForm({ ...form, sku: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="p-price" className="text-xs font-medium">Price (INR ₹) *</label>
                <Input
                  id="p-price"
                  required
                  placeholder="499.00"
                  value={form.price_rupees}
                  onChange={(e) => setForm({ ...form, price_rupees: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="p-cat" className="text-xs font-medium">Category</label>
                <select
                  id="p-cat"
                  value={form.category_id}
                  onChange={(e) => setForm({ ...form, category_id: e.target.value })}
                  className="h-9 w-full rounded-md border border-border bg-background px-2.5 text-sm"
                >
                  <option value="">Uncategorized</option>
                  {categoriesQuery.data?.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>
              {!editingProduct ? (
                <div className="space-y-1.5">
                  <label htmlFor="p-stock" className="text-xs font-medium">Initial Stock</label>
                  <Input
                    id="p-stock"
                    type="number"
                    min={0}
                    value={form.stock_quantity}
                    onChange={(e) => setForm({ ...form, stock_quantity: e.target.value })}
                  />
                </div>
              ) : null}
              <div className="space-y-1.5">
                <label htmlFor="p-compat" className="text-xs font-medium">Compatibility</label>
                <Input
                  id="p-compat"
                  placeholder="e.g., USB-C devices, iPhone 15 series"
                  value={form.compatibility}
                  onChange={(e) => setForm({ ...form, compatibility: e.target.value })}
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="p-desc" className="text-xs font-medium">Description</label>
              <textarea
                id="p-desc"
                rows={3}
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
            </div>

            <div className="flex flex-wrap gap-5 text-sm">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.track_inventory}
                  onChange={(e) => setForm({ ...form, track_inventory: e.target.checked })}
                />
                Track inventory
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.is_published}
                  onChange={(e) => setForm({ ...form, is_published: e.target.checked })}
                />
                Published (visible on shop)
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.is_featured}
                  onChange={(e) => setForm({ ...form, is_featured: e.target.checked })}
                />
                Featured on home
              </label>
            </div>

            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
                Close
              </Button>
              <Button type="submit" disabled={saveProductMut.isPending}>
                {saveProductMut.isPending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : null}
                <span>{editingProduct ? 'Save Changes' : 'Create Product'}</span>
              </Button>
            </div>
          </form>

          {editingProduct ? (
            <div className="mt-4 space-y-3 border-t border-border pt-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-foreground">Product Images</h3>
                <div>
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    className="sr-only"
                    id="product-image-upload"
                    onChange={(e) => void handleImageUpload(e.target.files?.[0])}
                  />
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={uploadingImage}
                    onClick={() => fileInputRef.current?.click()}
                  >
                    {uploadingImage ? (
                      <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                    ) : (
                      <ImagePlus className="size-4" aria-hidden="true" />
                    )}
                    <span>Upload Image</span>
                  </Button>
                </div>
              </div>

              {imageError ? (
                <p role="alert" className="text-xs text-destructive">
                  {imageError}
                </p>
              ) : null}

              {imageNotice ? (
                <p className="text-xs text-emerald-700">{imageNotice}</p>
              ) : null}

              {editingProduct.images.length === 0 ? (
                <p className="text-xs text-muted-foreground">No images uploaded yet.</p>
              ) : (
                <div className="grid grid-cols-3 gap-3 sm:grid-cols-4">
                  {editingProduct.images.map((img) => (
                    <div
                      key={img.id}
                      className="group relative overflow-hidden rounded-md border border-border"
                    >
                      <img
                        src={resolveImageUrl(img.url)}
                        alt={img.alt_text ?? editingProduct.name}
                        className="aspect-square w-full object-cover"
                      />
                      <button
                        type="button"
                        aria-label="Delete image"
                        onClick={() => void handleImageDelete(img.id)}
                        className="absolute top-1 right-1 inline-flex size-7 items-center justify-center rounded-md bg-background/90 text-destructive shadow-xs hover:bg-destructive hover:text-white"
                      >
                        <Trash2 className="size-3.5" aria-hidden="true" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : null}
        </DialogContent>
      </Dialog>

      {/* Bulk CSV Import Dialog */}
      <Dialog open={bulkOpen} onOpenChange={setBulkOpen}>
        <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Bulk Import Products (CSV)</DialogTitle>
            <DialogDescription>
              Add many products at once from Excel or Google Sheets. Leave SKU blank to create one automatically.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-muted/40 p-4">
              <div className="space-y-1 text-xs text-muted-foreground">
                <p className="font-medium text-foreground">Quick 3-step guide</p>
                <p>1. Download the template and fill it in using Excel or Google Sheets.</p>
                <p>2. Save as <strong>.csv</strong> (leave SKU blank if you do not have one).</p>
                <p>3. Upload below to check for mistakes before importing.</p>
              </div>
              <Button type="button" variant="outline" size="sm" onClick={downloadProductTemplateCsv}>
                <Download className="size-4" aria-hidden="true" />
                Download CSV Template
              </Button>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <input
                ref={csvInputRef}
                type="file"
                accept=".csv,text/csv"
                className="sr-only"
                id="bulk-csv-upload"
                onChange={(e) => void handleCsvSelect(e.target.files?.[0])}
              />
              <Button
                type="button"
                variant="outline"
                onClick={() => csvInputRef.current?.click()}
              >
                <Upload className="size-4" aria-hidden="true" />
                Choose CSV File
              </Button>
              {bulkFileName ? (
                <span className="text-xs text-muted-foreground">{bulkFileName}</span>
              ) : null}
            </div>

            {bulkHeaderError ? (
              <p role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {bulkHeaderError}
              </p>
            ) : null}

            {bulkError ? (
              <p role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {bulkError}
              </p>
            ) : null}

            {bulkResult ? (
              <div
                role="status"
                className="space-y-2 rounded-md border border-emerald-200 bg-emerald-50/70 p-3 text-sm text-emerald-950"
              >
                <p className="font-semibold">
                  Import finished — Created: {bulkResult.created_count}, Duplicates skipped:{' '}
                  {bulkResult.skipped_count}, Errors: {bulkResult.error_count}
                </p>
                <p className="text-xs text-emerald-900">
                  Tip: Click <strong>Missing Photos</strong> on the Products page to add photos from your phone.
                </p>
                {bulkResult.results.some((r) => r.status !== 'created') ? (
                  <ul className="max-h-32 list-disc space-y-1 overflow-y-auto pl-5 text-xs">
                    {bulkResult.results
                      .filter((r) => r.status !== 'created')
                      .map((r) => (
                        <li key={`${r.row_number}-${r.name}`}>
                          Row {r.row_number} ({r.name}): {r.message}
                        </li>
                      ))}
                  </ul>
                ) : null}
              </div>
            ) : null}

            {bulkRows.length > 0 ? (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="flex flex-wrap gap-2">
                    <Badge>Valid: {validBulkRows.length}</Badge>
                    {invalidBulkCount > 0 ? (
                      <Badge variant="destructive">Needs fix: {invalidBulkCount}</Badge>
                    ) : null}
                  </div>
                  <span className="text-muted-foreground">
                    Showing {bulkRows.length} row{bulkRows.length === 1 ? '' : 's'}
                  </span>
                </div>

                <div className="max-h-72 overflow-auto rounded-md border border-border">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead className="w-14">Row</TableHead>
                        <TableHead>Product Name</TableHead>
                        <TableHead>Category</TableHead>
                        <TableHead>SKU</TableHead>
                        <TableHead>Price</TableHead>
                        <TableHead>Stock</TableHead>
                        <TableHead>Status</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {bulkRows.map((row) => (
                        <TableRow
                          key={row.rowNumber}
                          className={row.error ? 'bg-destructive/5' : undefined}
                        >
                          <TableCell className="text-xs text-muted-foreground">
                            {row.rowNumber}
                          </TableCell>
                          <TableCell className="font-medium">{row.name || '—'}</TableCell>
                          <TableCell className="text-xs">{row.category_name ?? 'Uncategorized'}</TableCell>
                          <TableCell className="font-mono text-xs">{row.sku || 'Auto'}</TableCell>
                          <TableCell className="text-xs">{row.price_rupees ? `₹${row.price_rupees}` : '—'}</TableCell>
                          <TableCell className="text-xs">{row.stock_quantity}</TableCell>
                          <TableCell className="text-xs">
                            {row.error ? (
                              <span className="font-medium text-destructive">{row.error}</span>
                            ) : (
                              <span className="text-emerald-700">Ready</span>
                            )}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>

                <div className="flex justify-end gap-2">
                  <Button type="button" variant="outline" onClick={() => setBulkOpen(false)}>
                    Close
                  </Button>
                  <Button
                    type="button"
                    disabled={validBulkRows.length === 0 || bulkImportMut.isPending}
                    onClick={() => bulkImportMut.mutate()}
                  >
                    {bulkImportMut.isPending ? (
                      <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                    ) : (
                      <Upload className="size-4" aria-hidden="true" />
                    )}
                    <span>Import Valid Products ({validBulkRows.length})</span>
                  </Button>
                </div>
              </div>
            ) : (
              <div className="flex justify-end">
                <Button type="button" variant="outline" onClick={() => setBulkOpen(false)}>
                  Close
                </Button>
              </div>
            )}
          </div>
        </DialogContent>
      </Dialog>

      {/* Duplicate Product Dialog */}
      <Dialog open={Boolean(duplicateTarget)} onOpenChange={(o) => !o && setDuplicateTarget(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Duplicate Product</DialogTitle>
            <DialogDescription>
              {duplicateTarget
                ? `Create a similar copy of "${duplicateTarget.name}" in seconds.`
                : ''}
            </DialogDescription>
          </DialogHeader>
          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault()
              setDupError(null)
              duplicateMut.mutate()
            }}
          >
            {dupError ? (
              <p role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {dupError}
              </p>
            ) : null}

            <div className="space-y-1.5">
              <label htmlFor="dup-name" className="text-xs font-medium">
                New Product Name *
              </label>
              <Input
                id="dup-name"
                required
                value={dupName}
                onChange={(e) => setDupName(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <label htmlFor="dup-sku" className="text-xs font-medium">
                Optional SKU (leave blank for auto)
              </label>
              <Input
                id="dup-sku"
                placeholder="Leave blank to auto-generate"
                value={dupSku}
                onChange={(e) => setDupSku(e.target.value)}
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor="dup-price" className="text-xs font-medium">
                  Price (INR ₹) *
                </label>
                <Input
                  id="dup-price"
                  required
                  value={dupPrice}
                  onChange={(e) => setDupPrice(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="dup-stock" className="text-xs font-medium">
                  Initial Stock
                </label>
                <Input
                  id="dup-stock"
                  type="number"
                  min={0}
                  value={dupStock}
                  onChange={(e) => setDupStock(e.target.value)}
                />
              </div>
            </div>

            <div className="space-y-2 text-sm">
              <label
                className={`flex items-center gap-2 ${
                  duplicateTarget && duplicateTarget.images.length === 0 ? 'opacity-50' : ''
                }`}
              >
                <input
                  type="checkbox"
                  disabled={Boolean(duplicateTarget && duplicateTarget.images.length === 0)}
                  checked={dupCopyImage && Boolean(duplicateTarget && duplicateTarget.images.length > 0)}
                  onChange={(e) => setDupCopyImage(e.target.checked)}
                />
                Copy photo from original
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={dupPublished}
                  onChange={(e) => setDupPublished(e.target.checked)}
                />
                Publish right away
              </label>
            </div>

            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setDuplicateTarget(null)}>
                Cancel
              </Button>
              <Button type="submit" disabled={duplicateMut.isPending}>
                {duplicateMut.isPending ? (
                  <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                ) : (
                  <Copy className="size-4" aria-hidden="true" />
                )}
                <span>Create Copy</span>
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Inventory Adjustment Dialog */}
      <Dialog open={Boolean(stockTarget)} onOpenChange={(o) => !o && setStockTarget(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Adjust Stock</DialogTitle>
            <DialogDescription>
              {stockTarget ? `${stockTarget.name} (current: ${stockTarget.stock_quantity})` : ''}
            </DialogDescription>
          </DialogHeader>
          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault()
              setStockError(null)
              stockMut.mutate()
            }}
          >
            {stockError ? (
              <p role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {stockError}
              </p>
            ) : null}
            <div className="space-y-1.5">
              <label htmlFor="s-delta" className="text-xs font-medium">
                Quantity Change (e.g. +10 or -2) *
              </label>
              <Input
                id="s-delta"
                type="number"
                required
                value={stockDelta}
                onChange={(e) => setStockDelta(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="s-reason" className="text-xs font-medium">
                Reason *
              </label>
              <Input
                id="s-reason"
                required
                placeholder="Supplier restock / damaged item / count correction"
                value={stockReason}
                onChange={(e) => setStockReason(e.target.value)}
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setStockTarget(null)}>
                Cancel
              </Button>
              <Button type="submit" disabled={stockMut.isPending}>
                Apply Adjustment
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </section>
  )
}
