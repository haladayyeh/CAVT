'use client'

import { useEffect, useState } from 'react'
import { cn } from '@/lib/utils'
import { useLang } from './hooks'
import type { Lang } from './i18n'
import { NAV_WORDMARK_ID } from './intro'
import { CavtLogo } from './logo'
import { glideTo } from './smooth-scroll'
import { ThemeToggle } from './theme-toggle'

export function focusSignIn() {
  const el = document.getElementById('signin')
  if (el) glideTo(el, () => document.getElementById('username')?.focus({ preventScroll: true }))
}

const SECTIONS = ['about', 'how', 'tips'] as const

export function SiteNav({ logoVisible, ready }: { logoVisible: boolean; ready: boolean }) {
  const { t, lang, setLang } = useLang()
  const [scrolled, setScrolled] = useState(false)
  const [active, setActive] = useState<string | null>(null)

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) setActive(entry.target.id)
        }
      },
      { rootMargin: '-45% 0px -50% 0px' },
    )
    SECTIONS.forEach((id) => {
      const el = document.getElementById(id)
      if (el) observer.observe(el)
    })
    const top = document.getElementById('signin')
    const topObserver = new IntersectionObserver(([e]) => e.isIntersecting && setActive(null), {
      rootMargin: '-45% 0px -50% 0px',
    })
    if (top) topObserver.observe(top)
    return () => {
      observer.disconnect()
      topObserver.disconnect()
    }
  }, [])

  const labels = { about: t.nav.about, how: t.nav.how, tips: t.nav.tips }

  return (
    <header
      className={cn(
        'fixed inset-x-0 top-0 z-50 border-b transition-[background-color,border-color] duration-500',
        scrolled ? 'border-border bg-background/85 backdrop-blur-md' : 'border-transparent bg-background',
      )}
    >
      <nav aria-label={t.nav.menu} className="mx-auto flex h-18 max-w-7xl items-center justify-between gap-2 px-5 sm:gap-6 md:h-20 md:px-10">
        <a
          href="#top"
          className={cn(
            'rounded-md focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary',
            logoVisible ? 'opacity-100' : 'opacity-0',
          )}
        >
          {/* Remounted when the intro lands, so the name opens at that moment. */}
          <CavtLogo key={String(logoVisible)} wordId={NAV_WORDMARK_ID} />
        </a>

        <ul
          className={cn('hidden items-center gap-9 transition-opacity duration-700 md:flex', ready ? 'opacity-100' : 'opacity-0')}
        >
          {SECTIONS.map((id) => (
            <li key={id}>
              <a
                href={`#${id}`}
                aria-current={active === id ? 'true' : undefined}
                className={cn(
                  'group relative py-2 text-sm font-medium transition-colors',
                  active === id ? 'text-primary' : 'text-muted-foreground hover:text-foreground',
                )}
              >
                {labels[id]}
                <span
                  aria-hidden="true"
                  className={cn(
                    'absolute inset-x-0 -bottom-0.5 h-px origin-center bg-primary transition-transform duration-500',
                    active === id ? 'scale-x-100' : 'scale-x-0 group-hover:scale-x-100',
                  )}
                />
              </a>
            </li>
          ))}
        </ul>

        <div className={cn('flex items-center gap-1.5 transition-opacity sm:gap-3 duration-700', ready ? 'opacity-100' : 'opacity-0')}>
          <div role="group" aria-label={t.nav.lang} className="flex items-center text-xs font-semibold tracking-wide">
            {(['ar', 'en'] as Lang[]).map((code, i) => (
              <span key={code} className="flex items-center">
                {i === 1 && (
                  <span aria-hidden="true" className="mx-1 text-border">
                    /
                  </span>
                )}
                <button
                  type="button"
                  lang={code}
                  aria-pressed={lang === code}
                  onClick={() => setLang(code)}
                  className={cn(
                    'rounded-sm px-1.5 py-1 transition-colors focus-visible:outline-2 focus-visible:outline-primary',
                    lang === code ? 'text-primary' : 'text-muted-foreground hover:text-foreground',
                  )}
                >
                  {code === 'ar' ? 'AR' : 'EN'}
                  <span className="sr-only">{code === 'ar' ? ' العربية' : ' English'}</span>
                </button>
              </span>
            ))}
          </div>
          <ThemeToggle />
          <button
            type="button"
            onClick={focusSignIn}
            className="rounded-full border border-foreground/15 px-3 py-2 text-sm font-semibold whitespace-nowrap sm:px-4 text-foreground transition-colors hover:border-primary hover:text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          >
            {t.nav.signIn}
          </button>
        </div>
      </nav>
    </header>
  )
}
