import { useEffect, useRef, useState } from 'react'
import { api, type ChatResponse, type ChatTurn, type Session } from './api'
import { useLang } from './i18n'
import { StatusBadge, Warn } from './ui'

const fmtMs = (ms: number) => ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`

type Message = { role: 'user' | 'assistant'; content: string; response?: ChatResponse; ms?: number; serverMs?: number; error?: boolean }

// Turns "[1]" in the answer into buttons that open the cited source.
function AnswerText({ text, onCite }: { text: string; onCite: (n: number) => void }) {
  const parts = text.split(/(\[\d+\])/g)
  return (
    <>
      {parts.map((p, i) => {
        const m = p.match(/^\[(\d+)\]$/)
        return m
          ? <button key={i} onClick={() => onCite(Number(m[1]))} className="mx-0.5 rounded bg-sky-100 px-1 text-xs font-semibold text-sky-800 hover:bg-sky-200">{m[1]}</button>
          : <span key={i}>{p}</span>
      })}
    </>
  )
}

// `initial` is a question handed over by another page (e.g. Agreements): it is sent once, then cleared via onInitialSent.
export function Chat({ session, onOpen, initial, onInitialSent }: {
  session: Session; onOpen: (id: string, page?: number) => void; initial?: string; onInitialSent?: () => void
}) {
  const { t } = useLang()
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const bottom = useRef<HTMLDivElement>(null)

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, busy])
  const sentInitial = useRef(false)
  useEffect(() => {
    if (!initial || sentInitial.current) return
    sentInitial.current = true
    onInitialSent?.()
    send(initial)
  }, [initial])  // eslint-disable-line react-hooks/exhaustive-deps

  async function send(question?: string) {
    const text = (question ?? input).trim()
    if (!text || busy) return
    const history: ChatTurn[] = messages.filter(m => !m.error).map(m => ({ role: m.role, content: m.content }))
    setMessages(m => [...m, { role: 'user', content: text }])
    setInput('')
    setBusy(true)
    const t0 = performance.now()
    try {
      const res = await api.chat(session, text, history)
      setMessages(m => [...m, { role: 'assistant', content: res.answer, response: res, ms: Math.round(performance.now() - t0), serverMs: res._ms }])
    } catch (e) {
      setMessages(m => [...m, { role: 'assistant', content: String(e instanceof Error ? e.message : e), error: true }])
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex-1 space-y-5 overflow-y-auto rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        {messages.length === 0 && (
          <div className="space-y-2">
            <p className="text-sm text-slate-500">{t.examples}</p>
            <div className="flex flex-wrap gap-2">
              {[t.ex1, t.ex2, t.ex3, t.ex4].map(q => (
                <button key={q} onClick={() => send(q)} className="rounded-full border px-3 py-1 text-sm hover:bg-slate-50">{q}</button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={m.role === 'user' ? 'flex justify-end' : ''}>
            <div className={m.role === 'user' ? 'max-w-[85%]' : 'max-w-[92%] space-y-2'}>
              <div dir="auto" className={`whitespace-pre-wrap rounded-lg px-3 py-2 leading-relaxed ${
                m.role === 'user' ? 'bg-slate-900 text-white' : m.error ? 'bg-red-50 text-red-700' : 'bg-slate-100'}`}>
                {m.response
                  ? <AnswerText text={m.content} onCite={n => { const c = m.response!.citations[n - 1]; if (c) onOpen(c.documentId, c.page) }} />
                  : m.content}
              </div>
              {m.response && <Evidence res={m.response} ms={m.ms} serverMs={m.serverMs} onOpen={onOpen} />}
            </div>
          </div>
        ))}
        {busy && <p className="animate-pulse text-sm text-slate-400">{t.searching}</p>}
        <div ref={bottom} />
      </div>
      <form className="mt-3 flex gap-2" onSubmit={e => { e.preventDefault(); send() }}>
        <input dir="auto" value={input} onChange={e => setInput(e.target.value)} maxLength={2000}
          placeholder={t.askPlaceholder} className="flex-1 rounded-lg border px-3 py-2" />
        <button type="submit" disabled={busy} className="rounded-lg bg-slate-900 px-4 py-2 text-white disabled:opacity-50">{t.send}</button>
      </form>
    </div>
  )
}

function Evidence({ res, ms, serverMs, onOpen }: { res: ChatResponse; ms?: number; serverMs?: number; onOpen: (id: string, page?: number) => void }) {
  const { t } = useLang()
  return (
    <div className="space-y-2 text-sm">
      {res.flags.length > 0 && (
        <div className="flex flex-wrap gap-2">{res.flags.map(f => <Warn key={f}>{t.flags[f] ?? f}</Warn>)}</div>
      )}
      {res.citations.length > 0 && (
        <div>
          <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-400">{t.sources}</p>
          <ol className="space-y-1">
            {res.citations.map((c, i) => (
              <li key={i}>
                <button onClick={() => onOpen(c.documentId, c.page)}
                  className="w-full rounded border border-slate-200 px-2 py-1.5 text-start hover:border-sky-300 hover:bg-sky-50">
                  <span className="me-2 rounded bg-sky-100 px-1 text-xs font-semibold text-sky-800">{i + 1}</span>
                  <b dir="auto">{c.title}</b>
                  {c.page ? <span className="ms-1 text-slate-500">· {t.page} {c.page}</span> : null}
                  <span className="ms-2"><StatusBadge status={c.status} /></span>
                  {c.snippet && <span dir="auto" className="mt-1 block text-xs text-slate-500">«{c.snippet}»</span>}
                </button>
              </li>
            ))}
          </ol>
        </div>
      )}
      {res.proposedActionIds.length > 0 && <p className="text-slate-600">{t.proposed} (#{res.proposedActionIds.join(', #')})</p>}
      {ms !== undefined && (
        <p className="text-xs tabular-nums text-slate-400">
          ⏱ {t.responseTime}: {fmtMs(ms)}{serverMs !== undefined && ` (${t.server} ${fmtMs(serverMs)})`}
        </p>
      )}
    </div>
  )
}
