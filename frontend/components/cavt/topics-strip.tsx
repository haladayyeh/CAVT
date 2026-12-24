'use client'

import { useEffect, useRef } from 'react'
import { useLang, useReducedMotion } from './hooks'

/* A slanted ribbon under the hero: the subjects CAVT's documents cover, always moving from right to left.
   It speeds up while the page is being scrolled and stops under the pointer. */
const COPIES = 4 // enough to fill a very wide screen; the track moves by exactly one copy

export function TopicsStrip() {
  const { t, lang } = useLang()
  const reduced = useReducedMotion()
  const track = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const el = track.current
    if (!el || reduced) return
    const run = el.animate([{ transform: 'translateX(0)' }, { transform: `translateX(${-100 / COPIES}%)` }], {
      duration: (el.scrollWidth / COPIES / 70) * 1000, // 70 pixels a second
      iterations: Infinity,
    })
    let lastY = scrollY, rate = 1, target = 1, held = false, frame = 0
    const ease = () => {
      rate += ((held ? 0 : target) - rate) * 0.1
      target += (1 - target) * 0.08
      run.playbackRate = rate
      frame = Math.abs(rate - (held ? 0 : 1)) > 0.01 || target > 1.02 ? requestAnimationFrame(ease) : 0
    }
    const wake = () => {
      if (!frame) frame = requestAnimationFrame(ease)
    }
    const onScroll = () => {
      target = Math.min(4, 1 + Math.abs(scrollY - lastY) / 14)
      lastY = scrollY
      wake()
    }
    const hold = (e: PointerEvent) => {
      held = e.type === 'pointerenter' && e.pointerType === 'mouse'
      wake()
    }
    addEventListener('scroll', onScroll, { passive: true })
    el.addEventListener('pointerenter', hold)
    el.addEventListener('pointerleave', hold)
    return () => {
      run.cancel()
      cancelAnimationFrame(frame)
      removeEventListener('scroll', onScroll)
      el.removeEventListener('pointerenter', hold)
      el.removeEventListener('pointerleave', hold)
    }
  }, [lang, reduced])

  return (
    <div className="relative overflow-clip py-10">
      <div dir="ltr" className="-mx-6 -rotate-2 overflow-hidden bg-[var(--ribbon)] py-4 md:py-5">
        <div ref={track} className="flex w-max">
          {Array.from({ length: COPIES }, (_, copy) => (
            <ul key={copy} aria-label={t.topics.label} aria-hidden={copy > 0 || undefined} className="flex shrink-0 items-center">
              {t.topics.items.map((item) => (
                <li key={item} className="flex items-center">
                  <span dir="auto" className="px-6 text-xl leading-snug font-bold whitespace-nowrap text-foreground md:px-8 md:text-2xl">{item}</span>
                  <svg viewBox="0 0 13 17" aria-hidden="true" className="h-5 w-auto shrink-0 rotate-6 fill-primary">
                    <path d="M0 0h8.6L13 4.4V17H0Z" />
                    <path d="M3 7h7M3 10h7M3 13h4.2" fill="none" strokeWidth="1" className="stroke-[var(--ribbon)]" />
                  </svg>
                </li>
              ))}
            </ul>
          ))}
        </div>
      </div>
    </div>
  )
}
