import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Archive,
  ArrowLeft,
  ImagePlus,
  Loader2,
  Package,
  Pencil,
  Plus,
  Trash2,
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
  createAdminCategory,
  createAdminProduct,
  deleteAdminProductImage,
  fetchAdminCategories,
  fetchAdminProducts,
  formatPriceINR,
  resolveImageUrl,
  rupeesToPaise,
  updateAdminProduct,
  uploadAdminProductImage,
  type AdminProduct,
} from './catalog-api'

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

  const [newCategoryName, setNewCategoryName] = useState('')
  const [catFeedback, setCatFeedback] = useState<string | null>(null)

  const [dialogOpen, setDialogOpen] = useState(false)
  const [editingProduct, setEditingProduct] = useState<AdminProduct | null>(null)
  const [form, setForm] = useState<ProductFormState>(EMPTY_FORM)
  const [formError, setFormError] = useState<string | null>(null)
  const [imageError, setImageError] = useState<string | null>(null)
  const [uploadingImage, setUploadingImage] = useState(false)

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
    queryFn: ({ signal }) => fetchAdminProducts({ limit: 50, offset: 0 }, signal),
  })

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

  const openCreate = () => {
    setEditingProduct(null)
    setForm(EMPTY_FORM)
    setFormError(null)
    setImageError(null)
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
    setDialogOpen(true)
  }

  const handleImageUpload = async (file: File | undefined) => {
    if (!file || !editingProduct) return
    setImageError(null)
    setUploadingImage(true)
    try {
      const uploaded = await uploadAdminProductImage(editingProduct.id, file, editingProduct.name)
      setEditingProduct({
        ...editingProduct,
        images: [...editingProduct.images, uploaded],
      })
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
            Manage catalog details, prices, inventory adjustments, and product photos (ADMIN only; audited).
          </p>
        </div>

        <Button onClick={openCreate}>
          <Plus className="size-4" aria-hidden="true" />
          Add Product
        </Button>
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
        <CardHeader>
          <CardTitle className="text-lg">All Products</CardTitle>
        </CardHeader>
        <CardContent>
          {productsQuery.isLoading ? (
            <Skeleton className="h-40 w-full rounded-md" />
          ) : productsQuery.isError ? (
            <p className="text-sm text-destructive">
              Could not load products. Confirm your account has the ADMIN role.
            </p>
          ) : productsQuery.data && productsQuery.data.items.length === 0 ? (
            <div className="flex flex-col items-center py-10 text-center">
              <Package className="size-8 text-muted-foreground" aria-hidden="true" />
              <p className="mt-2 text-sm text-muted-foreground">
                No products yet. Click <strong>Add Product</strong> to create your first item.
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
                  {productsQuery.data?.items.map((p) => (
                    <TableRow key={p.id}>
                      <TableCell>
                        <div className="flex items-center gap-3">
                          {p.images[0] ? (
                            <img
                              src={resolveImageUrl(p.images[0].url)}
                              alt={p.images[0].alt_text ?? p.name}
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
                ? 'Update product details or upload/remove JPEG, PNG, or WebP images (max 5 MB).'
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
                Reason (required for audit log) *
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
