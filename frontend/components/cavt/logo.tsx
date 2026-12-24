import type { CSSProperties } from 'react'
import { cn } from '@/lib/utils'

/*
 * The official artwork is used as an alpha mask (extracted from the supplied logo
 * with its geometry untouched) so it can be tinted with any theme token.
 */
const ASSETS = {
  wordmark: { src: '/brand/cavt-wordmark.png', ratio: '1464 / 468' },
  lockup: { src: '/brand/cavt-lockup.png', ratio: '1464 / 704' },
  mark: { src: '/brand/cavt-mark.png', ratio: '364 / 468' },
} as const

type Variant = keyof typeof ASSETS

function BrandMask({
  variant,
  className,
  id,
  label,
}: {
  variant: Variant
  className?: string
  id?: string
  label?: string
}) {
  const { src, ratio } = ASSETS[variant]
  const style: CSSProperties = { aspectRatio: ratio, maskImage: `url(${src})`, WebkitMaskImage: `url(${src})` }
  return (
    <span
      id={id}
      role={label ? 'img' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      className={cn('brand-mask block bg-current', className)}
      style={style}
    />
  )
}

export function CavtMark({ className }: { className?: string }) {
  return <BrandMask variant="mark" className={cn('h-4', className)} />
}

export function CavtWordmark({ className, id }: { className?: string; id?: string }) {
  return <BrandMask variant="wordmark" id={id} label="CAVT" className={cn('h-6', className)} />
}

export function CavtLockup({ className }: { className?: string }) {
  return (
    <BrandMask
      variant="lockup"
      label="CAVT — College of Advanced Vocational Training in Jordan"
      className={cn('h-16', className)}
    />
  )
}

/* The full official logo, for the page headers. The span with wordId marks where its CAVT letters are
   (the top 468 of 704 units): the intro flies the word exactly onto them. */
export function CavtLogo({ className, wordId }: { className?: string; wordId?: string }) {
  return (
    // Lowered so the CAVT letters, not the whole logo, sit level with the menu words.
    <span dir="ltr" className={cn('relative flex w-fit translate-y-[16.7%] text-primary', className)}>
      {wordId && <span id={wordId} aria-hidden="true" className="absolute inset-x-0 top-0 h-[66.477%]" />}
      <CavtLockup className="logo-name h-10 md:h-13" />
    </span>
  )
}
