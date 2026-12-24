'use client'

import { Moon, Sun } from 'lucide-react'
import { useSyncExternalStore } from 'react'
import { useLang, useReducedMotion } from './hooks'

/* The class on <html> is the single source of truth; the script in app/layout.tsx sets it before first paint. */
function subscribe(callback: () => void) {
  const observer = new MutationObserver(callback)
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] })
  return () => observer.disconnect()
}

export function ThemeToggle() {
  const { t } = useLang()
  const reduced = useReducedMotion()
  const dark = useSyncExternalStore(
    subscribe,
    () => document.documentElement.classList.contains('dark'),
    () => false,
  )

  const toggle = () => {
    const apply = () => {
      document.documentElement.classList.toggle('dark', !dark)
      try {
        localStorage.setItem('cavt-theme', dark ? 'light' : 'dark')
      } catch {
        /* Storage can be blocked: the theme still changes for this visit. */
      }
    }
    if (!reduced && document.startViewTransition) document.startViewTransition(apply)
    else apply()
  }

  const label = dark ? t.nav.toLight : t.nav.toDark
  const Icon = dark ? Sun : Moon
  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={label}
      title={label}
      className="grid size-9 shrink-0 place-items-center rounded-full text-muted-foreground transition-colors hover:bg-muted hover:text-primary focus-visible:outline-2 focus-visible:outline-primary"
    >
      <Icon className="size-4" strokeWidth={1.75} aria-hidden="true" />
    </button>
  )
}
