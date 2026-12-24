'use client'

import { createContext, useContext, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import type { Dictionary, Lang } from './i18n'

const REDUCED_QUERY = '(prefers-reduced-motion: reduce)'

function subscribeReduced(callback: () => void) {
  const mql = window.matchMedia(REDUCED_QUERY)
  mql.addEventListener('change', callback)
  return () => mql.removeEventListener('change', callback)
}

export function useReducedMotion() {
  return useSyncExternalStore(
    subscribeReduced,
    () => window.matchMedia(REDUCED_QUERY).matches,
    () => false,
  )
}

export function useInView<T extends Element>({
  once = true,
  threshold = 0.2,
  rootMargin = '0px 0px -8% 0px',
}: { once?: boolean; threshold?: number; rootMargin?: string } = {}) {
  const ref = useRef<T>(null)
  const [inView, setInView] = useState(false)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setInView(true)
          if (once) observer.disconnect()
        } else if (!once) {
          setInView(false)
        }
      },
      { threshold, rootMargin },
    )
    observer.observe(el)
    return () => observer.disconnect()
  }, [once, threshold, rootMargin])

  return [ref, inView] as const
}

type LangContextValue = {
  lang: Lang
  dir: 'rtl' | 'ltr'
  t: Dictionary
  setLang: (lang: Lang) => void
}

export const LangContext = createContext<LangContextValue | null>(null)

export function useLang() {
  const ctx = useContext(LangContext)
  if (!ctx) throw new Error('useLang must be used within LangContext')
  return ctx
}
