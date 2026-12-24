'use client'

import { useEffect, useRef, useState, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

/* Appears when scrolled to. On the welcome page (.page-flow) it hides again once it is back below the screen,
   so it plays on every way down; in the workspace it plays once, so lists never move while someone works. */
export function Reveal({
  children,
  delay = 0,
  className,
  visible,
}: {
  children: ReactNode
  delay?: number
  className?: string
  visible?: boolean
}) {
  const ref = useRef<HTMLDivElement>(null)
  const [inView, setInView] = useState(false)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const replay = !!el.closest('.page-flow')
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setInView(true)
          if (!replay) observer.disconnect()
        } else if (replay) setInView(false)
      },
      // Everything above the screen counts as seen, so "not intersecting" always means "still below".
      { threshold: 0, rootMargin: '1000000px 0px -12% 0px' },
    )
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  const shown = visible ?? inView
  return (
    <div
      ref={ref}
      data-visible={shown}
      className={cn('reveal', className)}
      style={{ transitionDelay: shown ? `${delay}ms` : '0ms' }}
    >
      {children}
    </div>
  )
}
