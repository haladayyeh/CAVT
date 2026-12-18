import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { useGSAP } from '@gsap/react'
import gsap from 'gsap'
import { api, setUnauthorizedHandler, tokenSecondsLeft, type DemoUser, type Session } from './api'
import { Admin } from './Admin'
import { Approvals } from './Approvals'
import { Audit } from './Audit'
import { Chat } from './Chat'
import { Dashboard } from './Dashboard'
import { DocumentPanel } from './DocumentPanel'
import { Explorer } from './Explorer'
import { Filing } from './Filing'
import { Followups } from './Followups'
import { Partners } from './Partners'
import { LangProvider, LangToggle, useLang } from './i18n'

type Tab = 'home' | 'ask' | 'docs' | 'partners' | 'followups' | 'filing' | 'approvals' | 'audit' | 'admin'
const SESSION_KEY = 'cavt.session'

// The token lives in sessionStorage: it survives a reload, is gone when the tab closes, and is dropped when it expires.
function loadSession(): Session | null {
  try {
    const s = JSON.parse(sessionStorage.getItem(SESSION_KEY) ?? 'null') as Session | null
    return s && tokenSecondsLeft(s.token) > 30 ? s : null
  } catch { return null }
}

export default function App() {
  return <LangProvider><Shell /></LangProvider>
}

function Shell() {
  const { t } = useLang()
  const [session, setSessionState] = useState<Session | null>(loadSession)
  const [notice, setNotice] = useState('')
  const [tab, setTab] = useState<Tab>('home')
  const [open, setOpen] = useState<{ id: string; page?: number } | null>(null)
  const [ask, setAsk] = useState<string | undefined>()
  const main = useRef<HTMLElement>(null)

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

  // A short fade when switching pages (skipped when the OS asks for reduced motion).
  useGSAP(() => {
    if (!main.current) return
    const mm = gsap.matchMedia()
    mm.add('(prefers-reduced-motion: no-preference)', () => { gsap.from(main.current, { autoAlpha: 0, y: 6, duration: 0.25, ease: 'power1.out', clearProps: 'all' }) })
    return () => mm.revert()
  }, { dependencies: [tab, session?.username] })

  if (!session) return <Login notice={notice} onLogin={s => { setNotice(''); setSession(s); setTab('home') }} />

  async function signOut() {
    await api.logout(session!).catch(() => {})
    setSession(null)
  }

  const openDoc = (id: string, page?: number) => setOpen({ id, page })
  const nav: [Tab, string, string][] = [
    ['home', t.tabHome, 'M3 12l9-8 9 8M5 10v10h14V10'],
    ['ask', t.tabAsk, 'M4 5h16v11H8l-4 4z'],
    ['docs', t.tabDocs, 'M6 3h9l5 5v13H6zM14 3v6h6'],
    ['partners', t.tabPartners, 'M8 11l3 3 5-5M3 12l4-4 3 1 4-3 3 1 4 4-5 6H8z'],
    ['followups', t.tabFollowups, 'M12 7v5l3 3M12 3a9 9 0 100 18 9 9 0 000-18z'],
    ['filing', t.tabFiling, 'M3 7h6l2 2h10v11H3z'],
    ['approvals', t.tabApprovals, 'M5 12l4 4 10-10'],
    ...(session.role === 'admin' ? [
      ['audit', t.tabAudit, 'M4 19h16M7 16V9m5 7V5m5 11v-4'],
      ['admin', t.tabAdmin, 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM9 12l2 2 4-4'],
    ] as [Tab, string, string][] : []),
  ]

  return (
    <div className="flex h-screen flex-col md:flex-row">
      <aside className="flex shrink-0 flex-col border-b bg-white md:w-60 md:border-e md:border-b-0">
        <div className="flex items-center justify-between gap-2 px-4 py-3 md:block md:py-5">
          <div className="flex items-center gap-2">
            <span className="grid h-7 w-7 place-items-center rounded-lg bg-slate-900 text-xs font-bold text-white">CA</span>
            <span className="font-semibold leading-tight">{t.appName}</span>
          </div>
          <div className="md:hidden"><LangToggle /></div>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-2 pb-2 md:flex-1 md:flex-col md:overflow-visible md:px-3">
          {nav.map(([k, label, icon]) => (
            <button key={k} onClick={() => setTab(k)} aria-current={tab === k ? 'page' : undefined}
              className={`flex shrink-0 items-center gap-2.5 rounded-lg px-3 py-2 text-sm transition ${tab === k ? 'bg-slate-900 text-white' : 'text-slate-600 hover:bg-slate-100'}`}>
              <svg viewBox="0 0 24 24" className="h-4 w-4 shrink-0" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={icon} /></svg>
              {label}
            </button>
          ))}
        </nav>
        <div className="hidden space-y-2 border-t p-3 md:block">
          <div className="text-sm">
            <div className="font-medium">{session.displayName}</div>
            <div className="text-xs text-slate-500">{t.roles[session.role] ?? session.role}{session.department && ` · ${t.depts[session.department] ?? session.department}`}</div>
          </div>
          <div className="flex gap-2">
            <LangToggle />
            <button onClick={signOut} className="rounded border px-2 py-1 text-sm text-slate-600 hover:bg-slate-100">{t.signOut}</button>
          </div>
        </div>
        <div className="flex items-center justify-between border-t px-4 py-2 text-xs md:hidden">
          <span>{session.displayName} · {t.roles[session.role]}</span>
          <button onClick={signOut} className="rounded border px-2 py-1">{t.signOut}</button>
        </div>
      </aside>
      <main ref={main} className="flex min-h-0 min-w-0 flex-1 flex-col p-4 md:p-6">
        <div className="mx-auto flex min-h-0 w-full max-w-6xl flex-1 flex-col">
          {tab === 'home' && <Dashboard session={session} onOpen={openDoc} go={setTab} />}
          {tab === 'ask' && <Chat key={session.username} session={session} onOpen={openDoc} initial={ask} onInitialSent={() => setAsk(undefined)} />}
          {tab === 'docs' && <Explorer session={session} onOpen={openDoc} />}
          {tab === 'partners' && <Partners session={session} onOpen={openDoc} onAsk={q => { setAsk(q); setTab('ask') }} />}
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

function Login({ onLogin, notice }: { onLogin: (s: Session) => void; notice?: string }) {
  const { t } = useLang()
  const [users, setUsers] = useState<DemoUser[]>([])
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const card = useRef<HTMLDivElement>(null)
  useEffect(() => { api.demoUsers().then(setUsers).catch(() => setError(t.apiDown)) }, [t.apiDown])
  useGSAP(() => {
    const mm = gsap.matchMedia()
    mm.add('(prefers-reduced-motion: no-preference)', () => {
      gsap.from('[data-reveal]', { y: 14, autoAlpha: 0, duration: 0.5, ease: 'power2.out', stagger: 0.06, clearProps: 'all' })
    })
    return () => mm.revert()
  }, { scope: card })

  async function signIn(u: string, p: string) {
    if (!u.trim() || !p) return setError(t.login.required)
    setBusy(true); setError('')
    try { onLogin(await api.login(u.trim(), p)) }
    catch (e) {
      const status = (e as { status?: number }).status
      setError(status === 429 ? t.rateLimited : status === 401 ? t.login.wrong : t.apiDown)
    } finally { setBusy(false) }
  }
  const submit = (e: FormEvent) => { e.preventDefault(); signIn(username, password) }

  return (
    <div className="grid min-h-screen place-items-center bg-slate-100 p-4">
      <div ref={card} className="w-full max-w-md">
        <div data-reveal className="mb-6 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-slate-900 text-sm font-bold text-white">CA</span>
            <h1 className="text-xl font-semibold">{t.appName}</h1>
          </div>
          <LangToggle />
        </div>
        <div data-reveal className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
          <p className="mb-4 text-sm text-slate-600">{t.tagline}</p>
          {notice && <p role="status" className="mb-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">{notice}</p>}
          <form onSubmit={submit} className="space-y-3" noValidate>
            <label className="grid gap-1 text-sm">
              {t.login.username}
              <input value={username} onChange={e => setUsername(e.target.value)} autoComplete="username" dir="ltr"
                className="rounded-lg border px-3 py-2" required maxLength={64} />
            </label>
            <label className="grid gap-1 text-sm">
              {t.login.password}
              <input type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" dir="ltr"
                className="rounded-lg border px-3 py-2" required maxLength={128} />
            </label>
            {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
            <button type="submit" disabled={busy} className="w-full rounded-lg bg-slate-900 py-2 font-medium text-white hover:bg-slate-700 disabled:opacity-60">
              {busy ? t.login.signingIn : t.login.submit}
            </button>
          </form>
        </div>
        <div data-reveal className="mt-4">
          <p className="mb-2 text-center text-xs text-slate-500">{t.login.or} · {t.login.demo}</p>
          <div className="grid grid-cols-2 gap-2">
            {users.map(u => (
              <DemoButton key={u.username} onClick={() => { setUsername(u.username); setPassword('demo123'); signIn(u.username, 'demo123') }}>
                <span className="block font-medium">{u.displayName}</span>
                <span className="text-xs text-slate-500">{t.roles[u.role] ?? u.role}{u.department && ` · ${t.depts[u.department] ?? u.department}`}</span>
              </DemoButton>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

function DemoButton({ onClick, children }: { onClick: () => void; children: ReactNode }) {
  return <button onClick={onClick} className="rounded-xl bg-white px-3 py-2 text-start text-sm ring-1 ring-slate-200 transition hover:ring-sky-300">{children}</button>
}
