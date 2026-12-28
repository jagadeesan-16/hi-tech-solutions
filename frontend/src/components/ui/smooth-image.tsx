import { Package } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

interface SmoothImageProps {
  src: string
  alt: string
  width?: number
  height?: number
  className?: string
  loading?: 'lazy' | 'eager'
  fetchPriority?: 'high' | 'low' | 'auto'
  decoding?: 'async' | 'sync' | 'auto'
  fallbackIconClassName?: string
}

/**
 * Displays a smooth shimmer placeholder until the image finishes loading,
 * then fades it in cleanly so users never see torn top-to-bottom partial JPEGs.
 */
export function SmoothImage({
  src,
  alt,
  width,
  height,
  className = '',
  loading,
  fetchPriority,
  decoding = 'async',
  fallbackIconClassName = 'size-10',
}: SmoothImageProps) {
  const imgRef = useRef<HTMLImageElement | null>(null)
  const [status, setStatus] = useState<'loading' | 'loaded' | 'error'>('loading')

  useEffect(() => {
    const el = imgRef.current
    if (el && el.complete && el.naturalWidth > 0) {
      setStatus('loaded')
    } else {
      setStatus('loading')
    }
  }, [src])

  if (status === 'error') {
    return (
      <div className="flex size-full items-center justify-center bg-muted text-muted-foreground">
        <Package className={fallbackIconClassName} aria-hidden="true" />
      </div>
    )
  }

  return (
    <div className="relative size-full overflow-hidden bg-muted">
      {status === 'loading' ? (
        <div aria-hidden="true" className="image-shimmer absolute inset-0" />
      ) : null}
      <img
        ref={imgRef}
        src={src}
        alt={alt}
        width={width}
        height={height}
        loading={loading}
        fetchPriority={fetchPriority}
        decoding={decoding}
        onLoad={() => setStatus('loaded')}
        onError={() => setStatus('error')}
        className={`${className} transition-opacity duration-300 ease-out ${
          status === 'loaded' ? 'opacity-100' : 'opacity-0'
        }`}
      />
    </div>
  )
}
