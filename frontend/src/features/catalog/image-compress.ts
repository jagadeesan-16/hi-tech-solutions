/**
 * Pure client-side image optimizer for product uploads.
 * Resizes large phone camera photos (max 1400px longest edge) and compresses
 * to WebP/JPEG (~150-300 KB) so uploads are fast and free-tier storage lasts longer.
 */

const MAX_DIMENSION = 1200
const SKIP_UNDER_BYTES = 180 * 1024 // Skip already-small files (<180 KB)
const QUALITY = 0.78

export async function compressProductImage(file: File): Promise<File> {
  if (
    typeof document === 'undefined' ||
    !file.type.startsWith('image/') ||
    file.size <= SKIP_UNDER_BYTES
  ) {
    return file
  }

  try {
    const bitmap = await createImageBitmap(file)
    const longest = Math.max(bitmap.width, bitmap.height)
    const scale = longest > MAX_DIMENSION ? MAX_DIMENSION / longest : 1
    const targetW = Math.max(1, Math.round(bitmap.width * scale))
    const targetH = Math.max(1, Math.round(bitmap.height * scale))

    const canvas = document.createElement('canvas')
    canvas.width = targetW
    canvas.height = targetH
    const ctx = canvas.getContext('2d')
    if (!ctx) {
      bitmap.close()
      return file
    }

    ctx.drawImage(bitmap, 0, 0, targetW, targetH)
    bitmap.close()

    const preferredType = 'image/webp'
    let blob = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob(resolve, preferredType, QUALITY)
    )
    let outExt = 'webp'

    if (!blob || blob.type !== preferredType) {
      blob = await new Promise<Blob | null>((resolve) =>
        canvas.toBlob(resolve, 'image/jpeg', QUALITY)
      )
      outExt = 'jpg'
    }

    if (!blob || blob.size >= file.size) {
      return file
    }

    const baseName = file.name.replace(/\.[^.]+$/, '') || 'product'
    return new File([blob], `${baseName}.${outExt}`, { type: blob.type })
  } catch {
    // Gracefully fall back to original file if canvas compression is unavailable.
    return file
  }
}

export function formatBytesCompact(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}
