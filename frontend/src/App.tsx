import { useEffect, useState, type ReactNode } from 'react'
import { api, type DemoUser, type Session } from './api'
import { Approvals } from './Approvals'
import { Audit } from './Audit'
import { Chat } from './Chat'
import { DocumentPanel } from './DocumentPanel'
import { Filing } from './Filing'
import { Followups } from './Followups'
import { LangProvider, LangToggle, useLang } from './i18n'

type Tab = 'ask' | 'followups' | 'filing' | 'approvals' | 'audit'

export default function App() {
  return <LangProvider><Shell /></LangProvider>
}

function Shell() {
  const { t } = useLang()
  const [session, setSession] = useState<Session | null>(null)
  const [tab, setTab] = useState<Tab>('ask')
  const [open, setOpen] = useState<{ id: string; page?: number } | null>(null)

  if (!session) return <Login onLogin={s => { setSession(s); setTab('ask') }} />
  const openDoc = (id: string, page?: number) => setOpen({ id, page })
  const tabs: [Tab, string][] = [
    ['ask', t.tabAsk], ['followups', t.tabFollowups], ['filing', t.tabFiling], ['approvals', t.tabApprovals],
    ...(session.role === 'admin' ? [['audit', t.tabAudit] as [Tab, string]] : []),
  ]

  return (
    <div className="mx-auto flex h-screen max-w-6xl flex-col p-4">
      <header className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">{t.appName}</h1>
          <p className="text-sm text-slate-500">
            {session.displayName} · <b>{t.roles[session.role] ?? session.role}</b>
            {session.department && <> · {t.depts[session.department] ?? session.department}</>}
          </p>
        </div>
        <nav className="flex flex-wrap items-center gap-1">
          {tabs.map(([k, label]) => (
            <TabButton key={k} active={tab === k} onClick={() => setTab(k)}>{label}</TabButton>
          ))}
          <LangToggle />
          <button className="rounded px-3 py-1 text-sm text-slate-500 hover:bg-slate-200" onClick={() => { setSession(null); setOpen(null) }}>
            {t.switchUser}
          </button>
        </nav>
      </header>
      <main className="flex min-h-0 flex-1 flex-col">
        {tab === 'ask' && <Chat key={session.username} session={session} onOpen={openDoc} />}
        {tab === 'followups' && <Followups session={session} onOpen={openDoc} />}
        {tab === 'filing' && <Filing session={session} />}
        {tab === 'approvals' && <Approvals session={session} />}
        {tab === 'audit' && session.role === 'admin' && <Audit session={session} />}
      </main>
      {open && <DocumentPanel key={open.id} session={session} id={open.id} page={open.page} onClose={() => setOpen(null)} onOpen={id => setOpen({ id })} />}
    </div>
  )
}

function TabButton(p: { active: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button onClick={p.onClick}
      className={`rounded px-3 py-1 text-sm ${p.active ? 'bg-slate-900 text-white' : 'hover:bg-slate-200'}`}>
      {p.children}
    </button>
  )
}

function Login({ onLogin }: { onLogin: (s: Session) => void }) {
  const { t } = useLang()
  const [users, setUsers] = useState<DemoUser[]>([])
  const [error, setError] = useState('')
  useEffect(() => { api.demoUsers().then(setUsers).catch(() => setError(t.apiDown)) }, [t.apiDown])

  return (
    <div className="mx-auto mt-16 max-w-lg rounded-xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <div className="mb-1 flex items-center justify-between">
        <h1 className="text-xl font-semibold">{t.appName}</h1>
        <LangToggle />
      </div>
      <p className="mb-1 text-sm text-slate-600">{t.tagline}</p>
      <p className="mb-4 text-sm text-slate-500">{t.chooseUser}</p>
      {error && <p className="mb-2 text-sm text-red-600">{error}</p>}
      <div className="grid gap-2">
        {users.map(u => (
          <button key={u.username}
            className="flex items-center justify-between rounded border px-3 py-2 text-start hover:bg-slate-50"
            onClick={() => api.login(u.username, 'demo123').then(onLogin).catch(e => setError(String(e.message ?? e)))}>
            <span>{u.displayName}</span>
            <span className="text-sm text-slate-500">
              {t.roles[u.role] ?? u.role}{u.department && ` · ${t.depts[u.department] ?? u.department}`}
            </span>
          </button>
        ))}
      </div>
    </div>
  )
}
