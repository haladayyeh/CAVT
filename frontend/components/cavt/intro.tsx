'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { useLang, useReducedMotion } from './hooks'

const WIPE_END = 2100
const MOVE_DURATION = 950

export const NAV_WORDMARK_ID = 'nav-wordmark'

const MASK = 'url(/brand/cavt-wordmark.png)'

export function Intro({ onReveal, onDone }: { onReveal: () => void; onDone: () => void }) {
  const { t } = useLang()
  const reduced = useReducedMotion()
  const [exiting, setExiting] = useState(false)
  const wordRef = useRef<HTMLSpanElement>(null)
  const timers = useRef<number[]>([])
  const started = useRef(false)

  const exit = useCallback(() => {
    if (started.current) return
    started.current = true
    timers.current.forEach(clearTimeout)

    const word = wordRef.current
    const target = document.getElementById(NAV_WORDMARK_ID)
    if (word && target) {
      // Freeze the finished (fully filled) word first, then measure and fly it onto the nav logo.
      word.style.animation = 'none'
      word.style.backgroundPosition = '0 0'
      word.style.clipPath = 'none'
      const from = word.getBoundingClientRect()
      const to = target.getBoundingClientRect()
      const scale = to.height / from.height
      word.style.transition = `transform ${MOVE_DURATION}ms cubic-bezier(0.76, 0, 0.24, 1)`
      word.style.transform = `translate(${to.left - from.left}px, ${to.top - from.top}px) scale(${scale})`
    }

    setExiting(true)
    onReveal()
    timers.current.push(window.setTimeout(onDone, MOVE_DURATION + 50))
  }, [onReveal, onDone])

  useEffect(() => {
    if (reduced) {
      onReveal()
      onDone()
      return
    }
    document.documentElement.style.overflow = 'hidden'
    // Reserve the scrollbar space so the nav logo does not shift when the intro ends.
    document.documentElement.style.scrollbarGutter = 'stable'
    window.scrollTo(0, 0)
    timers.current.push(window.setTimeout(exit, WIPE_END))
    const pending = timers.current
    return () => {
      pending.forEach(clearTimeout)
      document.documentElement.style.overflow = ''
      document.documentElement.style.scrollbarGutter = ''
    }
  }, [reduced, onReveal, onDone, exit])

  return (
    <div
      data-exit={exiting}
      className="intro-overlay fixed inset-0 z-[100] flex flex-col items-center justify-center gap-10 bg-background"
      role="presentation"
    >
      <span
        ref={wordRef}
        dir="ltr"
        role="img"
        aria-label="CAVT"
        className="intro-word brand-mask block w-[min(55vw,24rem)]"
        style={{ aspectRatio: '1464 / 468', maskImage: MASK, WebkitMaskImage: MASK }}
      />
      <p className="intro-caption text-sm tracking-wide text-muted-foreground md:text-base">{t.introCaption}</p>
      <button
        type="button"
        onClick={exit}
        className="intro-skip absolute bottom-8 end-8 rounded-full border border-border bg-background px-4 py-2 text-xs font-medium text-muted-foreground transition-colors hover:border-foreground/30 hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
      >
        {t.skip}
      </button>
    </div>
  )
}
