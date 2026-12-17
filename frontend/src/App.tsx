import { useEffect, useState } from 'react'
import { api, type ChatResponse, type ChatTurn, type PendingAction, type Session } from './api'

const REVIEWERS = ['admin', 'records_officer']

const FLAG_TEXT: Record<string, string> = {
  no_evidence: 'No supporting document found',
  conflict: 'Sources contradict each other',
  low_ocr_confidence: 'Some text comes from a low-quality scan',
  superseded_source: 'Includes draft or superseded versions',
  uncertain_status: 'Status is uncertain',
  citation_removed_by_access_policy: 'Some sources were hidden by access policy',
}

export default function App() {
  const [session, setSession] = useState<Session | null>(null)
  const [tab, setTab] = useState<'chat' | 'approvals'>('chat')

  if (!session) return <Login onLogin={setSession} />
  return (
    <div className="mx-auto flex h-screen max-w-5xl flex-col p-4">
      <header className="mb-4 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">AI Documentation Officer</h1>
          <p className="text-sm text-slate-500">{session.displayName} · role: <b>{session.role}</b></p>
        </div>
        <nav className="flex gap-2">
          <TabButton active={tab === 'chat'} onClick={() => setTab('chat')}>Ask</TabButton>
          <TabButton active={tab === 'approvals'} onClick={() => setTab('approvals')}>Approvals</TabButton>
          <button className="rounded px-3 py-1 text-sm text-slate-500 hover:bg-slate-200" onClick={() => setSession(null)}>
            Switch user
          </button>
        </nav>
      </header>
      {tab === 'chat' ? <Chat session={session} /> : <Approvals session={session} />}
    </div>
  )
}

function TabButton(p: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button onClick={p.onClick}
      className={`rounded px-3 py-1 text-sm ${p.active ? 'bg-slate-900 text-white' : 'hover:bg-slate-200'}`}>
      {p.children}
    </button>
  )
}

function Login({ onLogin }: { onLogin: (s: Session) => void }) {
  const [users, setUsers] = useState<{ username: string; displayName: string; role: string }[]>([])
  const [error, setError] = useState('')
  useEffect(() => { api.demoUsers().then(setUsers).catch(() => setError('API not reachable')) }, [])

  return (
    <div className="mx-auto mt-24 max-w-md rounded-xl bg-white p-6 shadow">
      <h1 className="mb-1 text-xl font-semibold">AI Documentation Officer</h1>
      <p className="mb-4 text-sm text-slate-500">Demo: choose a user to see how permissions change the answers.</p>
      {error && <p className="mb-2 text-sm text-red-600">{error}</p>}
      <div className="grid gap-2">
        {users.map(u => (
          <button key={u.username}
            className="flex justify-between rounded border px-3 py-2 text-left hover:bg-slate-50"
            onClick={() => api.login(u.username, 'demo123').then(onLogin).catch(e => setError(String(e)))}>
            <span>{u.displayName}</span><span className="text-sm text-slate-500">{u.role}</span>
          </button>
        ))}
      </div>
    </div>
  )
}

type Message = { role: 'user' | 'assistant'; content: string; response?: ChatResponse; ms?: number }

function Chat({ session }: { session: Session }) {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)

  async function send() {
    const text = input.trim()
    if (!text || busy) return
    const history: ChatTurn[] = messages.map(m => ({ role: m.role, content: m.content }))
    setMessages(m => [...m, { role: 'user', content: text }])
    setInput('')
    setBusy(true)
    const t0 = performance.now()
    try {
      const res = await api.chat(session, text, history)
      setMessages(m => [...m, { role: 'assistant', content: res.answer, response: res, ms: Math.round(performance.now() - t0) }])
    } catch (e) {
      setMessages(m => [...m, { role: 'assistant', content: `Error: ${e}` }])
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <div className="flex-1 space-y-4 overflow-y-auto rounded-xl bg-white p-4 shadow">
        {messages.length === 0 && (
          <p className="text-sm text-slate-400">Ask in Arabic or English, e.g. "Find the latest approved procurement procedure" or "ما الذي اتفقنا عليه مع شركة النخبة؟"</p>
        )}
        {messages.map((m, i) => (
          <div key={i} className={m.role === 'user' ? 'text-right' : ''}>
            <div dir="auto"
              className={`inline-block max-w-[85%] whitespace-pre-wrap rounded-lg px-3 py-2 text-left ${m.role === 'user' ? 'bg-slate-900 text-white' : 'bg-slate-100'}`}>
              {m.content}
            </div>
            {m.response && <Evidence res={m.response} ms={m.ms} />}
          </div>
        ))}
        {busy && <p className="text-sm text-slate-400">Searching authorized sources…</p>}
      </div>
      <div className="mt-3 flex gap-2">
        <input dir="auto" value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => e.key === 'Enter' && send()}
          placeholder="Ask a question… / اكتب سؤالك" className="flex-1 rounded-lg border px-3 py-2" />
        <button onClick={send} disabled={busy} className="rounded-lg bg-slate-900 px-4 py-2 text-white disabled:opacity-50">Send</button>
      </div>
    </>
  )
}

function Evidence({ res, ms }: { res: ChatResponse; ms?: number }) {
  return (
    <div className="mt-2 max-w-[85%] space-y-2 text-sm">
      {res.flags.map(f => (
        <span key={f} className="mr-2 inline-block rounded bg-amber-100 px-2 py-0.5 text-amber-800">⚠ {FLAG_TEXT[f] ?? f}</span>
      ))}
      {res.citations.length > 0 && (
        <ol className="list-decimal space-y-1 pl-5 text-slate-600">
          {res.citations.map((c, i) => (
            <li key={i} dir="auto">
              <b>{c.title}</b>{c.page ? `, p. ${c.page}` : ''}
              {c.status && <span className="ml-2 rounded bg-slate-200 px-1.5 text-xs">{c.status}</span>}
              {c.snippet && <div className="text-xs text-slate-400">{c.snippet}</div>}
            </li>
          ))}
        </ol>
      )}
      {res.proposedActionIds.length > 0 && (
        <p className="text-slate-600">Proposed action sent for approval (#{res.proposedActionIds.join(', #')}).</p>
      )}
      {ms !== undefined && <p className="text-xs text-slate-400">{ms} ms</p>}
    </div>
  )
}

function Approvals({ session }: { session: Session }) {
  const [items, setItems] = useState<PendingAction[]>([])
  const [error, setError] = useState('')
  const isReviewer = REVIEWERS.includes(session.role)
  const load = () => api.actions(session).then(setItems).catch(e => setError(String(e)))
  useEffect(() => { load() }, [])

  async function review(a: PendingAction, approve: boolean) {
    const note = prompt(approve ? 'Approval note (optional)' : 'Reason for rejecting') ?? undefined
    let override: unknown
    if (approve) {
      const edited = prompt('Edit the proposal to override it, or keep it as is:', a.payload)
      if (edited && edited !== a.payload) {
        try { override = JSON.parse(edited) } catch { return setError('Override must be valid JSON') }
      }
    }
    await api.review(session, a.id, approve, note, override).catch(e => setError(String(e)))
    load()
  }

  return (
    <div className="flex-1 space-y-3 overflow-y-auto rounded-xl bg-white p-4 shadow">
      {!isReviewer && <p className="text-sm text-slate-500">You can see your own proposals. Only reviewers can approve.</p>}
      {error && <p className="text-sm text-red-600">{error}</p>}
      {items.length === 0 && <p className="text-sm text-slate-400">No pending actions.</p>}
      {items.map(a => (
        <div key={a.id} className="rounded border p-3">
          <div className="flex justify-between text-sm">
            <b>#{a.id} · {a.type}</b><span className="text-slate-500">by {a.proposedBy}</span>
          </div>
          <pre dir="auto" className="mt-2 overflow-x-auto rounded bg-slate-50 p-2 text-xs">{a.payload}</pre>
          {isReviewer && (
            <div className="mt-2 flex gap-2">
              <button onClick={() => review(a, true)} className="rounded bg-emerald-600 px-3 py-1 text-sm text-white">Approve / override</button>
              <button onClick={() => review(a, false)} className="rounded bg-red-600 px-3 py-1 text-sm text-white">Reject</button>
            </div>
          )}
        </div>
      ))}
    </div>
  )
}
