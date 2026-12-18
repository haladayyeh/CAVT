import { ArrowUp, BookMarked, CircleSlash, Clock3, FileSearch, FolderInput, Handshake, Lock, Sparkles, TimerReset, type LucideIcon } from 'lucide-react'
import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { api, type ChatResponse, type ChatTurn, type Session } from './api'
import { useLang } from './i18n'
import { useArrive, useReveal, useTypingDots } from './motion'
import { PageHeader, StatusBadge, Warn } from './ui'

const fmtMs = (ms: number) => ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`

type Message = { role: 'user' | 'assistant'; content: string; response?: ChatResponse; ms?: number; serverMs?: number; error?: boolean }

// Turns "[1]" in the answer into small numbered buttons that open the cited source.
function AnswerText({ text, onCite }: { text: string; onCite: (n: number) => void }) {
  const parts = text.split(/(\[\d+\])/g)
  return (
    <>
      {parts.map((p, i) => {
        const m = p.match(/^\[(\d+)\]$/)
        return m
          ? <button key={i} onClick={() => onCite(Number(m[1]))} aria-label={`source ${m[1]}`}
              className="mx-0.5 inline-grid h-5 min-w-5 place-items-center rounded-md bg-brand-600 px-1 align-[0.1em] text-[0.7rem] font-semibold text-white transition hover:bg-brand-800">{m[1]}</button>
          : <span key={i}>{p}</span>
      })}
    </>
  )
}

// The assistant (use cases 01-04). Every answer comes from the API, which searches only what this user may read.
// `initial` is a question handed over by another page (e.g. Agreements): it is sent once, then cleared via onInitialSent.
export function Chat({ session, onOpen, initial, onInitialSent }: {
  session: Session; onOpen: (id: string, page?: number) => void; initial?: string; onInitialSent?: () => void
}) {
  const { t } = useLang()
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const bottom = useRef<HTMLDivElement>(null)
  const thread = useRef<HTMLDivElement>(null)
  const box = useRef<HTMLTextAreaElement>(null)
  useArrive(thread, '[data-msg]', [messages.length, busy])
  useTypingDots(thread, busy)
  useReveal(thread, [messages.length === 0])

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [messages, busy])
  const sentInitial = useRef(false)
  useEffect(() => {
    if (!initial || sentInitial.current) return
    sentInitial.current = true
    onInitialSent?.()
    send(initial)
  }, [initial])  // eslint-disable-line react-hooks/exhaustive-deps
  // The composer grows with its text, up to a few lines.
  useEffect(() => {
    const el = box.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`
  }, [input])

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
      const status = (e as { status?: number }).status
      setMessages(m => [...m, { role: 'assistant', content: status === 429 ? t.rateLimited : String(e instanceof Error ? e.message : e), error: true }])
    } finally {
      setBusy(false)
    }
  }
  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send() }
  }

  const suggestions: [string, string, LucideIcon][] = [
    [t.ex1, t.uc[0], BookMarked], [t.ex2, t.uc[1], Handshake], [t.ex3, t.uc[2], FolderInput], [t.ex4, t.uc[3], TimerReset],
  ]

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <PageHeader eyebrow={t.chat.eyebrow} title={t.chat.title} subtitle={t.chat.subtitle} />
      <div ref={thread} className="glass relative flex min-h-[24rem] flex-1 flex-col overflow-hidden">
        <div className="flex-1 space-y-6 overflow-y-auto p-4 md:p-6">
          {messages.length === 0 && (
            <div className="mx-auto max-w-3xl py-6 text-center">
              <span data-reveal className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-gradient-to-br from-brand-500 to-brand-800 text-white shadow-[0_12px_30px_-12px_rgb(171_19_28/0.7)]">
                <Sparkles className="h-6 w-6" aria-hidden="true" />
              </span>
              <h2 data-reveal className="mt-4 text-xl font-semibold">{t.chat.emptyTitle}</h2>
              <p data-reveal className="mx-auto mt-1 max-w-lg text-sm text-stone-500">{t.examples}</p>
              <div className="mt-6 grid gap-3 text-start sm:grid-cols-2">
                {suggestions.map(([q, label, Icon]) => (
                  <button key={q} data-reveal onClick={() => send(q)} disabled={busy}
                    className="lift group flex items-start gap-3 rounded-2xl bg-white/70 p-4 ring-1 ring-brand-800/[0.07] hover:bg-white">
                    <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-brand-100 text-brand-700 transition group-hover:bg-brand-600 group-hover:text-white"><Icon className="h-4 w-4" aria-hidden="true" /></span>
                    <span>
                      <span className="eyebrow block">{label}</span>
                      <span className="mt-0.5 block text-sm font-medium text-ink" dir="auto">{q}</span>
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m, i) => m.role === 'user' ? (
            <div key={i} data-msg className="flex justify-end">
              <p dir="auto" className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-ee-md bg-gradient-to-br from-brand-600 to-brand-800 px-4 py-2.5 leading-relaxed text-white shadow-[0_10px_24px_-14px_rgb(92_16_21/0.8)]">{m.content}</p>
            </div>
          ) : (
            <div key={i} data-msg className="flex gap-3">
              <Avatar />
              <div className="min-w-0 max-w-[92%] flex-1 space-y-3">
                {m.response && m.response.flags.length > 0 && (
                  <div data-arrive-child className="flex flex-wrap gap-1.5">{m.response.flags.map(f => <Warn key={f}>{t.flags[f] ?? f}</Warn>)}</div>
                )}
                <div dir="auto" className={`whitespace-pre-wrap rounded-2xl rounded-ss-md px-4 py-3 leading-relaxed ring-1 ${
                  m.error ? 'bg-brand-50 text-brand-700 ring-brand-600/20' : 'bg-white/90 ring-brand-800/[0.07]'}`}>
                  {m.response
                    ? <AnswerText text={m.content} onCite={n => { const c = m.response!.citations[n - 1]; if (c) onOpen(c.documentId, c.page) }} />
                    : m.content}
                  {m.response && m.response.citations.length === 0 && m.response.flags.includes('no_evidence') && (
                    <p className="mt-2 flex items-center gap-1.5 text-xs text-stone-500"><CircleSlash className="h-3.5 w-3.5" aria-hidden="true" />{t.chat.noEvidence}</p>
                  )}
                </div>
                {m.response && <Evidence res={m.response} ms={m.ms} serverMs={m.serverMs} onOpen={onOpen} />}
              </div>
            </div>
          ))}

          {busy && (
            <div data-msg className="flex gap-3" role="status">
              <Avatar />
              <div className="flex items-center gap-3 rounded-2xl rounded-ss-md bg-white/90 px-4 py-3 ring-1 ring-brand-800/[0.07]">
                <span className="flex gap-1" aria-hidden="true">
                  {[0, 1, 2].map(i => <span key={i} data-dot className="h-1.5 w-1.5 rounded-full bg-brand-600 opacity-40" />)}
                </span>
                <span className="text-sm text-stone-500">{t.searching}</span>
              </div>
            </div>
          )}
          <div ref={bottom} />
        </div>

        <form className="border-t border-white/60 bg-white/40 p-3 backdrop-blur-md md:p-4" onSubmit={e => { e.preventDefault(); send() }}>
          <div className="glass-strong flex items-end gap-2 rounded-2xl p-2 focus-within:ring-2 focus-within:ring-brand-500/40">
            <textarea ref={box} rows={1} dir="auto" value={input} onChange={e => setInput(e.target.value)} onKeyDown={onKey} maxLength={2000}
              placeholder={t.askPlaceholder} aria-label={t.askPlaceholder}
              className="max-h-40 min-h-[2.5rem] flex-1 resize-none bg-transparent px-3 py-2 text-[0.95rem] outline-none placeholder:text-stone-400" />
            <button type="submit" disabled={busy || !input.trim()} className="btn btn-primary h-10 w-10 shrink-0 rounded-xl p-0" aria-label={t.send}>
              <ArrowUp className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
          <p className="mt-2 flex flex-wrap items-center justify-between gap-2 px-1 text-[0.7rem] text-stone-500">
            <span className="flex items-center gap-1.5"><Lock className="h-3 w-3" aria-hidden="true" />{t.chat.scope}</span>
            <span className="hidden sm:inline"><span className="kbd">Enter</span> {t.send} · <span className="kbd">Shift</span>+<span className="kbd">Enter</span> {t.chat.newline}</span>
          </p>
        </form>
      </div>
    </div>
  )
}

function Avatar() {
  return (
    <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-white ring-1 ring-brand-800/10" aria-hidden="true">
      <img src="/brand/cavt-mark.png" alt="" className="w-6" />
    </span>
  )
}

function Evidence({ res, ms, serverMs, onOpen }: { res: ChatResponse; ms?: number; serverMs?: number; onOpen: (id: string, page?: number) => void }) {
  const { t } = useLang()
  return (
    <div className="space-y-3 text-sm">
      {res.citations.length > 0 && (
        <div data-arrive-child>
          <p className="eyebrow mb-2 flex items-center gap-1.5"><FileSearch className="h-3.5 w-3.5" aria-hidden="true" />{t.sources} · {res.citations.length}</p>
          <ol className="grid gap-2 md:grid-cols-2">
            {res.citations.map((c, i) => (
              <li key={i}>
                <button onClick={() => onOpen(c.documentId, c.page)}
                  className="lift group flex h-full w-full gap-3 rounded-2xl bg-white/75 p-3 text-start ring-1 ring-brand-800/[0.07] hover:bg-white">
                  <span className="grid h-6 w-6 shrink-0 place-items-center rounded-lg bg-brand-100 text-xs font-semibold text-brand-700 transition group-hover:bg-brand-600 group-hover:text-white">{i + 1}</span>
                  <span className="min-w-0 flex-1">
                    <span className="flex flex-wrap items-center gap-1.5">
                      <b dir="auto" className="font-medium">{c.title}</b>
                      <StatusBadge status={c.status} />
                    </span>
                    {c.page ? <span className="text-xs text-stone-500">{t.page} {c.page}</span> : null}
                    {c.snippet && <span dir="auto" className="mt-1 line-clamp-3 block text-xs leading-relaxed text-stone-500">«{c.snippet}»</span>}
                  </span>
                </button>
              </li>
            ))}
          </ol>
        </div>
      )}
      {res.proposedActionIds.length > 0 && (
        <p data-arrive-child className="chip bg-sky-50 text-sky-800 ring-1 ring-inset ring-sky-600/20">{t.proposed} (#{res.proposedActionIds.join(', #')})</p>
      )}
      {ms !== undefined && (
        <p data-arrive-child className="flex items-center gap-1.5 text-xs tabular-nums text-stone-400">
          <Clock3 className="h-3 w-3" aria-hidden="true" />{t.responseTime}: {fmtMs(ms)}{serverMs !== undefined && ` (${t.server} ${fmtMs(serverMs)})`}
        </p>
      )}
    </div>
  )
}
