import { useSyncExternalStore } from 'react'
import type { Session } from './cavt-api'

/* The session lives in sessionStorage: it survives a reload and is gone when the tab closes. */
const KEY = 'cavt.session'
const listeners = new Set<() => void>()
let raw: string | null | undefined
let session: Session | null = null

function snapshot() {
  const now = sessionStorage.getItem(KEY)
  if (now !== raw) {
    raw = now
    try {
      session = now ? (JSON.parse(now) as Session) : null
    } catch {
      session = null
    }
  }
  return session
}

export function setSession(next: Session | null) {
  if (next) sessionStorage.setItem(KEY, JSON.stringify(next))
  else sessionStorage.removeItem(KEY)
  listeners.forEach((l) => l())
}

/* undefined while rendering on the server, null when signed out. */
export const useSession = () =>
  useSyncExternalStore<Session | null | undefined>(
    (l) => {
      listeners.add(l)
      return () => listeners.delete(l)
    },
    snapshot,
    () => undefined,
  )

/* Set when leaving the workspace: the welcome page then skips the intro and may show a message once. */
export const leaving = { skipIntro: false, expired: false }
