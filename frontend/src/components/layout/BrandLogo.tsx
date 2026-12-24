interface BrandLogoProps {
  size?: 'sm' | 'md' | 'lg'
  showWordmark?: boolean
  className?: string
}

const SIZE_CLASSES: Record<NonNullable<BrandLogoProps['size']>, { img: string; px: number; text: string }> = {
  sm: { img: 'size-8', px: 32, text: 'text-base' },
  md: { img: 'size-9', px: 36, text: 'text-lg' },
  lg: { img: 'size-12', px: 48, text: 'text-xl' },
}

export function BrandLogo({ size = 'md', showWordmark = true, className = '' }: BrandLogoProps) {
  const config = SIZE_CLASSES[size]

  return (
    <span className={`group/logo inline-flex items-center gap-2.5 ${className}`}>
      <span className="logo-emblem-wrap">
        <img
          src="/brand/logo.png"
          alt="HI-Tech-IT-Solutions logo"
          width={config.px}
          height={config.px}
          className={`${config.img} shrink-0 rounded-full object-cover ring-1 ring-border`}
        />
      </span>
      {showWordmark ? (
        <span className={`${config.text} font-semibold tracking-tight text-foreground transition-colors group-hover/logo:text-foreground`}>
          HI-Tech-IT-<span className="text-primary">Solutions</span>
        </span>
      ) : null}
    </span>
  )
}
