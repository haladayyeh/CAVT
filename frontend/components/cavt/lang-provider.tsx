'use client'

import { useEffect, useMemo, useSyncExternalStore, type ReactNode } from 'react'
import { LangContext } from './hooks'
import { dictionary, type Lang } from './i18n'

const KEY = 'cavt-lang'
const listeners = new Set<() => void>()
let current: Lang | undefined

function snapshot(): Lang {
  if (!current) {
    try {
      current = localStorage.getItem(KEY) === 'ar' ? 'ar' : 'en'
    } catch {
      current = 'en'
    }
  }
  return current
}
function setLang(lang: Lang) {
  current = lang
  try {
    localStorage.setItem(KEY, lang)
  } catch {
    /* Storage can be blocked: the language still changes for this visit. */
  }
  listeners.forEach((l) => l())
}

/* One language for the welcome page and the workspace, remembered between visits. */
export function LangProvider({ children }: { children: ReactNode }) {
  const lang = useSyncExternalStore(
    (l) => {
      listeners.add(l)
      return () => listeners.delete(l)
    },
    snapshot,
    () => 'en' as Lang,
  )
  const dir = lang === 'ar' ? 'rtl' : 'ltr'
  useEffect(() => {
    document.documentElement.lang = lang
    document.documentElement.dir = dir
  }, [lang, dir])
  const value = useMemo(() => ({ lang, dir, t: dictionary[lang], setLang }) as const, [lang, dir])
  return <LangContext.Provider value={value}>{children}</LangContext.Provider>
}
