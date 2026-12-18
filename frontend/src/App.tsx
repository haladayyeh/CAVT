import { useGSAP } from '@gsap/react'
import gsap from 'gsap'
import {
  Activity, ClipboardCheck, Files, FolderInput, Handshake, LayoutDashboard, LogOut, MessagesSquare, ShieldCheck, TimerReset,
  type LucideIcon,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Admin } from './Admin'
import { api, setUnauthorizedHandler, tokenSecondsLeft, type Session } from './api'
import { Approvals } from './Approvals'
import { Audit } from './Audit'
import { Chat } from './Chat'
import { Dashboard } from './Dashboard'
import { DocumentPanel } from './DocumentPanel'
import { Explorer } from './Explorer'
import { Filing } from './Filing'
import { Followups } from './Followups'
import { LangProvider, LangToggle, useLang } from './i18n'
import { Login } from './Login'
import { useNavIndicator, withMotion } from './motion'
import { ToastProvider } from './overlay'
import { Partners } from './Partners'

export type Tab = 'home' | 'ask' | 'docs' | 'partners' | 'followups' | 'filing' | 'approvals' | 'audit' | 'admin'
const SESSION_KEY = 'cavt.session'

// The token lives in sessionStorage: it survives a reload, is gone when the tab closes, and is dropped when it expires.
function loadSession(): Session | null {
  try {
    const s = JSON.parse(sessionStorage.getItem(SESSION_KEY) ?? 'null') as Session | null
    return s && tokenSecondsLeft(s.token) > 30 ? s : null
  } catch { return null }
}

export default function App() {
  return <LangProvider><ToastProvider><Shell /></ToastProvider></LangProvider>
}

function Shell() {
  const { t, lang } = useLang()
  const [session, setSessionState] = useState<Session | null>(loadSession)
  const [notice, setNotice] = useState('')
  const [tab, setTab] = useState<Tab>('home')
  const [open, setOpen] = useState<{ id: string; page?: number } | null>(null)
  const [ask, setAsk] = useState<string | undefined>()
  const main = useRef<HTMLElement>(null)
  const side = useRef<HTMLElement>(null)
  const nav = useRef<HTMLElement>(null)
  const pill = useRef<HTMLSpanElement>(null)

  const setSession = (s: Session | null) => {
    if (s) sessionStorage.setItem(SESSION_KEY, JSON.stringify(s)); else sessionStorage.removeItem(SESSION_KEY)
    setSessionState(s)
    setOpen(null)
  }

  // Expired or rejected token -> back to the sign-in screen with a message.
  useEffect(() => {
    setUnauthorizedHandler(() => { setSession(null); setNotice(t.sessionExpired) })
    if (!session) return
    const h = setTimeout(() => { setSession(null); setNotice(t.sessionExpired) }, Math.max(0, tokenSecondsLeft(session.token) - 30) * 1000)
    return () => clearTimeout(h)
  }, [session, t.sessionExpired])  // eslint-disable-line react-hooks/exhaustive-deps

  // Shell entrance: the sidebar slides in, its items follow, once per sign-in.
  useGSAP(() => {
    if (!session) return
    return withMotion(() => {
      gsap.timeline()
        .from(side.current, { x: lang === 'ar' ? 24 : -24, autoAlpha: 0, duration: 0.6, ease: 'expo.out' })
        .from('[data-nav-item], [data-nav-group]', { x: lang === 'ar' ? 10 : -10, autoAlpha: 0, duration: 0.35, ease: 'power2.out', stagger: 0.03, clearProps: 'all' }, 0.15)
    })
  }, { scope: side, dependencies: [session?.username] })

  // Page change: a short rise and fade of the new page.
  useGSAP(() => {
    if (!main.current) return
    return withMotion(() => { gsap.from(main.current!.firstElementChild, { autoAlpha: 0, y: 10, duration: 0.35, ease: 'power2.out', clearProps: 'all' }) })
  }, { dependencies: [tab, session?.username] })

  useNavIndicator(nav, pill, tab, [lang, session?.username])

  if (!session) return <Login notice={notice} onLogin={s => { setNotice(''); setSession(s); setTab('home') }} />

  async function signOut() {
    await api.logout(session!).catch(() => {})
    setSession(null)
  }

  const go = (k: Tab) => { setTab(k); main.current?.scrollTo({ top: 0 }) }
  const openDoc = (id: string, page?: number) => setOpen({ id, page })
  const groups: { label: string; items: [Tab, string, LucideIcon][] }[] = [
    { label: t.navWork, items: [
      ['home', t.tabHome, LayoutDashboard], ['ask', t.tabAsk, MessagesSquare], ['docs', t.tabDocs, Files],
      ['partners', t.tabPartners, Handshake], ['followups', t.tabFollowups, TimerReset],
    ] },
    { label: t.navRecords, items: [['filing', t.tabFiling, FolderInput], ['approvals', t.tabApprovals, ClipboardCheck]] },
    ...(session.role === 'admin' ? [{ label: t.navAdmin, items: [['audit', t.tabAudit, Activity], ['admin', t.tabAdmin, ShieldCheck]] as [Tab, string, LucideIcon][] }] : []),
  ]
  const initials = (session.displayName.split(' · ')[1] ?? session.displayName).slice(0, 1).toUpperCase()

  return (
    <div className="ambient flex h-dvh flex-col md:flex-row">
      <aside ref={side} className="relative z-10 shrink-0 md:m-3 md:me-0 md:w-64">
        <div className="surface-brand flex h-full flex-col overflow-hidden rounded-none md:rounded-[1.5rem]">
          <div className="flex items-center justify-between gap-3 px-4 py-3 md:block md:px-5 md:pt-6 md:pb-5">
            <div className="flex items-center gap-3 md:block">
              <img src="/brand/cavt-mark-light.png" alt="CAVT" className="h-6 w-auto md:h-8" />
              <div className="md:mt-3">
                <p className="text-sm font-semibold leading-tight">{t.appName}</p>
                <p className="hidden text-[0.7rem] text-white/60 md:block">{t.challenge}</p>
              </div>
            </div>
            <div className="flex items-center gap-1 md:hidden">
              <LangToggle tone="dark" />
              <button onClick={signOut} className="rounded-lg p-2 text-white/80 hover:bg-white/10" aria-label={t.signOut}><LogOut className="h-4 w-4" /></button>
            </div>
          </div>
          <nav ref={nav} aria-label={t.appName} className="relative flex gap-1 overflow-x-auto px-3 pb-3 md:flex-1 md:flex-col md:gap-0.5 md:overflow-y-auto md:overflow-x-visible">
            <span ref={pill} aria-hidden="true" className="invisible absolute top-0 left-0 rounded-xl bg-white/[0.14] shadow-[inset_0_1px_0_rgb(255_255_255/0.18)] ring-1 ring-white/15" />
            {/* Physical left/top on purpose: the pill is moved by measured offsets, which are physical in RTL too. */}
            {groups.map(g => (
              <div key={g.label} className="contents md:block">
                <p data-nav-group className="hidden px-3 pt-4 pb-1.5 text-[0.65rem] font-semibold uppercase tracking-[0.16em] text-white/45 md:block">{g.label}</p>
                {g.items.map(([k, label, Icon]) => (
                  <button key={k} data-nav={k} data-nav-item onClick={() => go(k)} aria-current={tab === k ? 'page' : undefined}
                    className={`relative flex shrink-0 items-center gap-3 rounded-xl px-3 py-2 text-sm transition-colors md:w-full ${tab === k ? 'font-medium text-white' : 'text-white/70 hover:bg-white/[0.06] hover:text-white'}`}>
                    <Icon className="h-[1.05rem] w-[1.05rem] shrink-0" strokeWidth={1.8} aria-hidden="true" />
                    <span className="whitespace-nowrap">{label}</span>
                  </button>
                ))}
              </div>
            ))}
          </nav>
          <div className="hidden border-t border-white/10 p-3 md:block">
            <div className="flex items-center gap-3 rounded-xl bg-white/[0.07] p-2.5">
              <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-white text-sm font-semibold text-brand-700">{initials}</span>
              <div className="min-w-0 text-sm">
                <p className="truncate font-medium"><bdi>{session.displayName}</bdi></p>
                <p className="truncate text-xs text-white/60">{t.roles[session.role] ?? session.role}{session.department && ` · ${t.depts[session.department] ?? session.department}`}</p>
              </div>
            </div>
            <div className="mt-2 flex gap-2">
              <LangToggle tone="dark" />
              <button onClick={signOut} className="flex flex-1 items-center justify-center gap-2 rounded-lg px-2 py-1.5 text-sm text-white/80 ring-1 ring-white/15 transition hover:bg-white/10 hover:text-white">
                <LogOut className="h-4 w-4" aria-hidden="true" />{t.signOut}
              </button>
            </div>
          </div>
        </div>
      </aside>
      <main ref={main} className="flex min-h-0 min-w-0 flex-1 flex-col overflow-y-auto">
        <div className="mx-auto flex w-full max-w-7xl flex-1 flex-col px-4 py-5 md:px-8 md:py-8">
          {tab === 'home' && <Dashboard session={session} onOpen={openDoc} go={go} />}
          {tab === 'ask' && <Chat key={session.username} session={session} onOpen={openDoc} initial={ask} onInitialSent={() => setAsk(undefined)} />}
          {tab === 'docs' && <Explorer session={session} onOpen={openDoc} />}
          {tab === 'partners' && <Partners session={session} onOpen={openDoc} onAsk={q => { setAsk(q); go('ask') }} />}
          {tab === 'followups' && <Followups session={session} onOpen={openDoc} />}
          {tab === 'filing' && <Filing session={session} />}
          {tab === 'approvals' && <Approvals session={session} />}
          {tab === 'audit' && session.role === 'admin' && <Audit session={session} />}
          {tab === 'admin' && session.role === 'admin' && <Admin session={session} />}
        </div>
      </main>
      {open && <DocumentPanel key={open.id} session={session} id={open.id} page={open.page} onClose={() => setOpen(null)} onOpen={id => setOpen({ id })} />}
    </div>
  )
}
