'use client'

import { ArrowUp, Check, History, Quote, RotateCcw, X } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { AiCore, STAGE } from '@/components/cavt/flow-parts'
import { useReducedMotion } from '@/components/cavt/hooks'
import { CavtMark } from '@/components/cavt/logo'
import { Reveal } from '@/components/cavt/reveal'
import { api, type Answer, type Citation, type Session, type Turn } from '@/lib/cavt-api'
import { clearChats, readChats, removeChat, saveChat, type Chat, type Exchange } from '@/lib/chats'
import { cn } from '@/lib/utils'
import { Chip, Drawer, errorText, formatTime, StatusChip, useTexts } from './ui'

export function Ask({ session, onOpen, first }: { session: Session; onOpen: (id: string, cite?: Citation) => void; first?: string }) {
  const { w, lang } = useTexts()
  const reduced = useReducedMotion()
  const [thread, setThread] = useState<Exchange[]>([])
  // Everyone can return to their last five conversations (kept in this browser only, under their own username).
  const keeps = true
  const [chats, setChats] = useState<Chat[]>(() => (keeps ? readChats(session.username) : []))
  const [chatId, setChatId] = useState(() => crypto.randomUUID())
  const [listOpen, setListOpen] = useState(false)
  const [text, setText] = useState('')
  const [step, setStep] = useState(0)
  const end = useRef<HTMLDivElement>(null)
  const box = useRef<HTMLTextAreaElement>(null)
  const sent = useRef(false)
  const last = thread.at(-1)
  const busy = !!last && !last.answer && !last.error
  const empty = thread.length === 0

  async function send(value: string) {
    const question = value.trim()
    if (!question || busy) return
    const history: Turn[] = thread.flatMap((x) => (x.answer ? [{ role: 'user' as const, content: x.question }, { role: 'assistant' as const, content: x.answer.answer }] : []))
    setText('')
    setStep(0)
    setThread((x) => [...x, { question }])
    const finish = (result: Partial<Exchange>) => setThread((x) => x.map((e, i) => (i === x.length - 1 ? { ...e, ...result } : e)))
    try {
      const started = performance.now()
      const reply = await api.ask(session, question, history)
      const answered: Exchange = { question, answer: reply, at: new Date().toISOString(), ms: Math.round(performance.now() - started) }
      finish(answered)
      if (keeps) setChats(saveChat(session.username, chatId, [...thread, answered]))
    } catch (e) {
      finish({ error: errorText(e, w) })
    }
  }

  const startNew = () => {
    setThread([])
    setChatId(crypto.randomUUID())
  }
  const resume = (chat: Chat) => {
    setListOpen(false)
    setChatId(chat.id)
    setThread(chat.thread.map((x) => ({ ...x, old: true })))
  }
  const remove = (id: string) => {
    setChats(removeChat(session.username, id))
    // A removed conversation that is open must not come back with the next answer under the same entry.
    if (id === chatId) setChatId(crypto.randomUUID())
  }
  const list = (
    <ChatList chats={chats} current={empty ? undefined : chatId} onOpen={resume} onRemove={remove}
      onClear={() => {
        setChats(clearChats(session.username))
        setChatId(crypto.randomUUID())
        setListOpen(false)
      }} />
  )

  // A question handed over by another page (Agreements) is sent once.
  useEffect(() => {
    if (!first || sent.current) return
    sent.current = true
    void send(first)
  }, [first])

  useEffect(() => {
    if (!busy) return
    const id = window.setInterval(() => setStep((s) => Math.min(s + 1, w.ask.steps.length - 1)), 900)
    return () => window.clearInterval(id)
  }, [busy, w])

  useEffect(() => {
    if (!empty) end.current?.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'end' })
  }, [thread, empty, reduced])

  useEffect(() => {
    const el = box.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 180)}px`
  }, [text])

  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      void send(text)
    }
  }

  const composer = (
    <form
      onSubmit={(e: FormEvent) => {
        e.preventDefault()
        void send(text)
      }}
      className="flex items-end gap-2 rounded-2xl border border-input bg-card p-2 shadow-[0_20px_50px_-30px_rgba(41,36,38,0.45)] transition-[border-color,box-shadow] duration-300 focus-within:border-primary focus-within:ring-4 focus-within:ring-primary/10"
    >
      <textarea ref={box} rows={1} dir="auto" value={text} onChange={(e) => setText(e.target.value)} onKeyDown={onKey} maxLength={2000} placeholder={w.ask.placeholder} aria-label={w.ask.placeholder}
        className="min-h-12 flex-1 resize-none bg-transparent px-4 py-3 text-base leading-relaxed text-foreground outline-none placeholder:text-muted-foreground" />
      <button type="submit" disabled={busy || !text.trim()} aria-label={w.ask.send}
        className="grid size-12 shrink-0 place-items-center rounded-xl bg-primary text-primary-foreground transition-[background-color,opacity,transform] duration-300 hover:bg-primary-hover active:scale-95 disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">
        <ArrowUp className="size-5" aria-hidden="true" />
      </button>
    </form>
  )

  if (empty) {
    const ideas = session.role === 'student' ? w.ask.student : session.role === 'employee' ? w.ask.staff : w.ask.lead
    return (
      <div data-ready="true" className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center py-6 md:py-10">
        <h1 className={cn('text-center font-heading text-[clamp(2.1rem,5.4vw,4rem)] font-bold text-balance text-foreground', lang === 'ar' ? 'leading-[1.35]' : 'leading-[1.08] tracking-[-0.04em]')}>
          {w.ask.title.split(' ').map((word, i, all) => (
            <span key={word + i} className={cn('word-inner whitespace-pre', i === all.length - 1 && 'text-primary')} style={{ animationDelay: `${i * 90}ms` }}>{word}{i < all.length - 1 && ' '}</span>
          ))}
        </h1>
        <p className="hero-fade mt-4 text-center text-lg text-pretty text-muted-foreground" style={{ animationDelay: '350ms' }}>{w.ask.sub}</p>
        <div className="hero-fade mt-10" style={{ animationDelay: '480ms' }}>
          {composer}
          <p className="mt-3 hidden text-center text-xs text-muted-foreground sm:block">{w.ask.enter}</p>
        </div>
        {chats.length > 0 && <Reveal delay={560} className="mt-10">{list}</Reveal>}
        <ul className={cn('grid gap-3 sm:grid-cols-2', chats.length > 0 ? 'mt-10' : 'mt-8')}>
          {ideas.map((idea, i) => (
            <li key={idea}>
              <Reveal delay={600 + i * 90} className="h-full">
                <button type="button" onClick={() => void send(idea)} className="flex h-full w-full items-center rounded-xl border border-border px-5 py-4 text-start text-[15px] leading-relaxed text-foreground transition-[border-color,background-color] duration-500 hover:border-primary/40 hover:bg-ivory focus-visible:outline-2 focus-visible:outline-primary">
                  <bdi>{idea}</bdi>
                </button>
              </Reveal>
            </li>
          ))}
        </ul>
      </div>
    )
  }

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col">
      <div className="mb-6 flex items-center justify-between gap-4">
        {chats.length > 0 ? (
          <button type="button" disabled={busy} onClick={() => setListOpen(true)} className="inline-flex items-center gap-1.5 rounded-sm text-sm font-medium text-muted-foreground transition-colors hover:text-primary disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary">
            <History className="size-3.5" aria-hidden="true" />{w.ask.chats}
          </button>
        ) : <span />}
        <button type="button" disabled={busy} onClick={startNew} className="inline-flex items-center gap-1.5 rounded-sm text-sm font-medium text-muted-foreground transition-colors hover:text-primary disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary">
          <RotateCcw className="size-3.5" aria-hidden="true" />{w.ask.again}
        </button>
      </div>
      <ol className="flex flex-1 flex-col gap-12">
        {thread.map((x, i) => (
          <li key={i} className="flex flex-col gap-6">
            <Reveal visible>
              <div className="flex items-start gap-3">
                <h2 dir="auto" className="flex-1 font-heading text-2xl leading-snug font-semibold tracking-tight text-pretty text-foreground md:text-[1.75rem]">{x.question}</h2>
                <span className="mt-2 grid size-5 shrink-0 place-items-center rounded-md bg-blush text-burgundy" aria-hidden="true"><Check className="size-3" /></span>
              </div>
            </Reveal>
            {x.answer && <AnswerCard answer={x.answer} onOpen={onOpen} old={x.old} at={x.at} ms={x.ms} onAgain={busy ? undefined : () => void send(x.question)} />}
            {x.error && <p role="alert" className="text-[15px] text-primary">{x.error}</p>}
            {!x.answer && !x.error && (
              <div className="grid place-items-center py-6">
                <AiCore stage={STAGE.processing} status={w.ask.steps[step]} animate={!reduced} />
              </div>
            )}
          </li>
        ))}
      </ol>
      <div ref={end} className="h-40 shrink-0" />
      <div className="sticky bottom-0 -mx-2 bg-linear-to-t from-background from-70% to-transparent px-2 pt-8 pb-5">{composer}</div>
      {listOpen && <Drawer title={w.ask.chats} onClose={() => setListOpen(false)}>{list}</Drawer>}
    </div>
  )
}

function ChatList({ chats, current, onOpen, onRemove, onClear }: { chats: Chat[]; current?: string; onOpen: (c: Chat) => void; onRemove: (id: string) => void; onClear: () => void }) {
  const { w, lang } = useTexts()
  return (
    <section aria-label={w.ask.chats}>
      <div className="flex items-baseline justify-between gap-4 border-b border-border pb-3">
        <h2 className="text-sm font-semibold text-primary">{current ? w.ask.lastFive : w.ask.chats}</h2>
        {chats.length > 0 && <button type="button" onClick={onClear} className="rounded-sm text-sm text-muted-foreground transition-colors hover:text-primary focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary">{w.ask.clear}</button>}
      </div>
      <ul>
        {chats.map((c) => (
          <li key={c.id} className="group flex items-center gap-2 border-b border-border">
            <button type="button" onClick={() => onOpen(c)} aria-current={c.id === current || undefined} className="min-w-0 flex-1 py-3.5 text-start focus-visible:outline-2 focus-visible:outline-primary">
              <span className={cn('block truncate font-medium transition-colors group-hover:text-primary', c.id === current ? 'text-primary' : 'text-foreground')}><bdi>{c.thread[0]?.question}</bdi></span>
              <span className="mt-0.5 block text-sm text-muted-foreground">{formatTime(c.at, lang)}{c.thread.length > 1 && ` · ${w.ask.count.replace('{n}', String(c.thread.length))}`}</span>
            </button>
            <button type="button" onClick={() => onRemove(c.id)} aria-label={`${w.ask.remove}: ${c.thread[0]?.question}`} title={w.ask.remove} className="grid size-9 shrink-0 place-items-center rounded-full text-muted-foreground transition-colors hover:bg-muted hover:text-primary focus-visible:outline-2 focus-visible:outline-primary">
              <X className="size-4" aria-hidden="true" />
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}

const WORD_MS = 20
/* Words, with a source mark such as [1] or [1, 2] always kept in one piece. */
const wordsOf = (line: string) => line.match(/(?:\[\d+(?:\s*[,،]\s*\d+)*\]|\S)+/g) ?? []

/* The welcome page's answer panel, with the real answer: it is written word by word, then come the warnings and the
   numbered sources. A press on the card shows everything at once. */
function AnswerCard({ answer, onOpen, old, at, ms, onAgain }: { answer: Answer; onOpen: (id: string, cite?: Citation) => void; old?: boolean; at?: string; ms?: number; onAgain?: () => void }) {
  const { w, lang } = useTexts()
  const lines = answer.answer.split('\n').filter((l) => l.trim())
  const words = lines.map(wordsOf)
  const starts = words.map((_, i) => words.slice(0, i).reduce((n, l) => n + l.length, 0))
  const after = words.reduce((n, l) => n + l.length, 0) * WORD_MS + 250
  const reduced = useReducedMotion()
  const [written, setWritten] = useState(false)
  const whole = written || !!old || reduced
  const appear = (delay: number) => (whole ? { animationName: 'none' } : { animationDelay: `${delay}ms` })

  useEffect(() => {
    if (whole) return
    const id = window.setTimeout(() => setWritten(true), after + 500)
    return () => window.clearTimeout(id)
  }, [whole, after])
  const flags = answer.flags.filter((f) => f !== 'no_evidence')

  return (
    <article
      onClickCapture={(e) => {
        if (whole) return
        // The first press only completes the text: it must not open a source that is not visible yet.
        e.preventDefault()
        e.stopPropagation()
        setWritten(true)
      }}
      className="rounded-2xl border border-primary/40 bg-card p-5 shadow-[0_30px_70px_-40px_rgba(122,14,21,0.5)] md:p-7">
      <span className="mb-4 grid size-7 place-items-center rounded-md bg-primary text-primary-foreground"><CavtMark className="h-4" /></span>
      <div className="flex flex-col gap-2 text-[17px] leading-[1.8] text-foreground">
        {words.map((line, l) => (
          <p key={l} dir="auto">
            {line.map((word, i) => (
              <span key={i} className="answer-word" style={appear((starts[l] + i) * WORD_MS)}>
                {word.split(/(\[\d+\])/).map((part, p) => {
                  const n = Number(part.match(/^\[(\d+)\]$/)?.[1])
                  const source = n ? answer.citations[n - 1] : undefined
                  return source ? (
                    <button key={p} type="button" onClick={() => onOpen(source.documentId, source)} aria-label={`${w.ask.source} ${n}: ${source.title}`}
                      className="mx-0.5 inline-grid h-5 min-w-5 place-items-center rounded-md bg-blush px-1 align-[0.1em] text-xs font-semibold text-burgundy transition-colors hover:bg-primary hover:text-primary-foreground focus-visible:outline-2 focus-visible:outline-primary">{n}</button>
                  ) : part
                })}{' '}
              </span>
            ))}
          </p>
        ))}
      </div>
      {flags.length > 0 && (
        <ul className="answer-word mt-5 flex flex-wrap items-center gap-2" style={appear(after)}>
          {flags.map((f) => <li key={f}><Chip tone="amber">{w.flags[f] ?? f}</Chip></li>)}
        </ul>
      )}
      {answer.citations.length > 0 && (
        <ul className="answer-word mt-6 flex flex-col gap-2 border-t border-border pt-5" style={appear(after)}>
          {answer.citations.map((c, i) => (
            <li key={c.documentId + i}>
              <button type="button" onClick={() => onOpen(c.documentId, c)} className="group flex w-full items-start gap-3 rounded-lg border border-primary/20 bg-blush/50 px-3.5 py-2.5 text-start transition-colors hover:border-primary focus-visible:outline-2 focus-visible:outline-primary">
                <span className="mt-0.5 flex items-center gap-1.5 text-xs font-semibold text-burgundy tabular-nums"><Quote className="size-3" aria-hidden="true" />[{i + 1}]</span>
                <span className="min-w-0 flex-1">
                  <span className="flex flex-wrap items-center gap-2 text-sm font-semibold text-foreground"><bdi>{c.title}</bdi>{c.status && c.status !== 'approved' && <StatusChip status={c.status} />}</span>
                  {c.snippet && <span dir="auto" className="mt-0.5 line-clamp-2 block text-[13px] leading-relaxed text-foreground/70">{c.snippet}</span>}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {!old && ms !== undefined && (
        <p className="answer-word mt-4 text-xs text-muted-foreground tabular-nums" style={appear(after)}>{w.ask.took.replace('{s}', (ms / 1000).toFixed(1))}</p>
      )}
      {old && at && (
        <p className="mt-5 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 text-sm text-muted-foreground">
          {w.ask.oldAnswer.replace('{date}', formatTime(at, lang))}
          <button type="button" disabled={!onAgain} onClick={onAgain} className="rounded-sm font-semibold text-primary underline-offset-4 hover:underline disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary">{w.ask.askAgain}</button>
        </p>
      )}
    </article>
  )
}
