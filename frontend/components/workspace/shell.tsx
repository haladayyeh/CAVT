'use client'

import { LogOut } from 'lucide-react'
import { useRouter } from 'next/navigation'
import { useEffect, useState } from 'react'
import { useLang } from '@/components/cavt/hooks'
import type { Lang } from '@/components/cavt/i18n'
import { CavtLogo } from '@/components/cavt/logo'
import { ThemeToggle } from '@/components/cavt/theme-toggle'
import { api, setExpiredHandler, type Citation, type Role, type Session } from '@/lib/cavt-api'
import { leaving, setSession, useSession } from '@/lib/session'
import { cn } from '@/lib/utils'
import { AddFile } from './add-file'
import { Approvals } from './approvals'
import { Ask } from './ask'
import { Audit } from './audit'
import { DocumentDrawer, Documents } from './documents'
import { Followups } from './followups'
import { Overview } from './overview'
import { Partners } from './partners'
import { Chip, personName, useTexts } from './ui'
import { Users } from './users'

export type Page = 'home' | 'ask' | 'file' | 'docs' | 'partners' | 'followups' | 'approvals' | 'audit' | 'users'

/* Which pages each role gets; the first one opens after signing in. This shapes the screen only:
   the CAVT API checks the permissions of every request itself. */
const STAFF: Page[] = ['home', 'ask', 'file', 'approvals', 'docs', 'partners', 'followups']
const PAGES: Record<Role, Page[]> = {
  student: ['ask'],
  employee: ['ask', 'file'],
  manager: STAFF,
  admin: [...STAFF, 'users', 'audit'],
}

export function Workspace() {
  const session = useSession()
  const router = useRouter()

  useEffect(() => {
    setExpiredHandler(() => {
      leaving.expired = true
      setSession(null)
    })
  }, [])
  useEffect(() => {
    if (session !== null) return
    leaving.skipIntro = true
    router.replace('/')
  }, [session, router])

  if (!session) return <div className="min-h-svh bg-background" />
  return <Shell key={session.username} session={session} />
}

function Shell({ session }: { session: Session }) {
  const { t, lang, dir, setLang } = useLang()
  const { w } = useTexts()
  const pages = PAGES[session.role] ?? PAGES.student
  const [page, setPage] = useState<Page>(pages[0])
  // the open document; from an answer's source, also that source, so the drawer shows the cited passage
  const [open, setOpenDoc] = useState<{ id: string; cite?: Citation } | null>(null)
  const setOpen = (id: string, cite?: Citation) => setOpenDoc({ id, cite })
  const [first, setFirst] = useState<string>()

  const go = (next: Page) => {
    setFirst(undefined)
    setPage(next)
    window.scrollTo({ top: 0, behavior: 'instant' })
  }
  const signOut = () => {
    void api.logout(session).catch(() => {})
    setSession(null)
  }

  return (
    <div lang={lang} dir={dir} className="flex min-h-svh flex-col bg-background">
      <header className="sticky top-0 z-40 border-b border-border bg-background/90 backdrop-blur-md">
        <div className="mx-auto flex h-18 max-w-7xl items-center justify-between gap-4 px-5 md:h-20 md:px-10">
          <div className="flex items-center gap-4">
            <CavtLogo />
            {session.demo && <span title={w.sampleHint}><Chip tone="amber">{w.sample}</Chip></span>}
          </div>
          <div className="flex items-center gap-1 sm:gap-3">
            <p className="hidden text-end text-sm leading-tight sm:block">
              <span className="block font-semibold text-foreground">{personName(session.displayName, lang)}</span>
              <span className="text-xs text-muted-foreground">{w.roles[session.role]}{session.department && ` · ${w.depts[session.department] ?? session.department}`}</span>
            </p>
            <div role="group" aria-label={t.nav.lang} className="flex items-center text-xs font-semibold tracking-wide">
              {(['ar', 'en'] as Lang[]).map((code) => (
                <button key={code} type="button" lang={code} aria-pressed={lang === code} onClick={() => setLang(code)}
                  className={cn('rounded-sm px-1.5 py-1 transition-colors focus-visible:outline-2 focus-visible:outline-primary', lang === code ? 'text-primary' : 'text-muted-foreground hover:text-foreground')}>
                  {code.toUpperCase()}
                </button>
              ))}
            </div>
            <ThemeToggle />
            <button type="button" onClick={signOut} aria-label={w.signOut} title={w.signOut} className="grid size-9 shrink-0 place-items-center rounded-full text-muted-foreground transition-colors hover:bg-muted hover:text-primary focus-visible:outline-2 focus-visible:outline-primary">
              <LogOut className="size-4 rtl:-scale-x-100" strokeWidth={1.75} aria-hidden="true" />
            </button>
          </div>
        </div>
        {pages.length > 1 && (
          <nav aria-label={t.nav.menu} className="mx-auto max-w-7xl overflow-x-auto px-5 [scrollbar-width:none] md:px-10">
            <ul className="flex gap-7">
              {pages.map((p) => (
                <li key={p}>
                  <button type="button" onClick={() => go(p)} aria-current={p === page ? 'page' : undefined}
                    className={cn('group relative pt-1 pb-3.5 text-sm font-medium whitespace-nowrap transition-colors focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary', p === page ? 'text-primary' : 'text-muted-foreground hover:text-foreground')}>
                    {w.tabs[p]}
                    <span aria-hidden="true" className={cn('absolute inset-x-0 bottom-0 h-0.5 origin-center bg-primary transition-transform duration-500', p === page ? 'scale-x-100' : 'scale-x-0 group-hover:scale-x-100')} />
                  </button>
                </li>
              ))}
            </ul>
          </nav>
        )}
      </header>
      <main key={page} className={cn('mx-auto flex w-full max-w-6xl flex-1 flex-col px-5 md:px-10', page === 'ask' ? 'pt-8' : 'py-12 md:py-20')}>
        {page === 'home' && <Overview session={session} onOpen={setOpen} go={go} />}
        {page === 'ask' && <Ask session={session} onOpen={setOpen} first={first} />}
        {page === 'file' && <AddFile session={session} />}
        {page === 'approvals' && <Approvals session={session} />}
        {page === 'docs' && <Documents session={session} onOpen={setOpen} />}
        {page === 'partners' && <Partners session={session} onOpen={setOpen} onAsk={(q) => { go('ask'); setFirst(q) }} />}
        {page === 'followups' && <Followups session={session} onOpen={setOpen} />}
        {page === 'users' && <Users session={session} />}
        {page === 'audit' && <Audit session={session} />}
      </main>
      {open && <DocumentDrawer key={open.id + (open.cite?.chunkId ?? '')} session={session} id={open.id} cite={open.cite} onOpen={setOpen} onClose={() => setOpenDoc(null)} />}
    </div>
  )
}
