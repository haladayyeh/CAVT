import { ArrowDownLeft, ArrowUpRight, Handshake, NotebookPen, Search, Sparkles } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, type Partner, type PartnerTrail, type Session } from './api'
import { useLang } from './i18n'
import { useReveal } from './motion'
import { EmptyState, ErrorText, LevelBadge, PageHeader, Skeleton, StatusBadge, Warn, fmtDate } from './ui'

// Use case 02, "what was agreed with Partner X": the trail of letters and minutes with each partner.
// The list and the trail come from the server after the access policy, so a partner known only through
// documents this user cannot see is not listed. The page shows evidence; the assistant writes the cited summary.
export function Partners({ session, onOpen, onAsk }: { session: Session; onOpen: (id: string) => void; onAsk: (question: string) => void }) {
  const { t } = useLang()
  const [partners, setPartners] = useState<Partner[] | null>(null)
  const [filter, setFilter] = useState('')
  const [selected, setSelected] = useState<string | null>(null)
  const [trail, setTrail] = useState<PartnerTrail | null>(null)
  const [error, setError] = useState('')
  const timeline = useRef<HTMLOListElement>(null)
  const page = useRef<HTMLDivElement>(null)
  useReveal(page, [partners !== null])
  useReveal(timeline, [trail?.name])

  useEffect(() => {
    api.partners(session)
      .then(list => { setPartners(list); if (list.length) setSelected(s => s ?? list[0].name) })
      .catch(e => setError(String(e.message ?? e)))
  }, [session])
  useEffect(() => {
    if (!selected) return
    let live = true
    api.partnerTrail(session, selected)
      .then(tr => { if (live) { setTrail(tr); setError('') } })
      .catch(e => { if (live) setError(String(e.message ?? e)) })
    return () => { live = false }
  }, [session, selected])

  const needle = filter.trim().toLowerCase()
  const shown = partners?.filter(p => !needle || p.aliases.some(a => a.toLowerCase().includes(needle)) || p.name.toLowerCase().includes(needle))
  // Show the name this user actually sees in the documents.
  const label = (p: { name: string; aliases: string[] }) => p.aliases.includes(p.name) ? p.name : p.aliases[0] ?? p.name

  return (
    <div ref={page} className="flex min-h-0 flex-1 flex-col">
      <PageHeader eyebrow={t.pt.eyebrow} title={t.pt.title} subtitle={t.pt.hint} />
      <div className="grid min-h-0 flex-1 gap-4 md:grid-cols-[19rem_1fr]">
        <div data-reveal className="glass flex min-h-0 flex-col gap-3 p-4 md:max-h-[calc(100dvh-12rem)]">
          <div className="relative">
            <Search className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" aria-hidden="true" />
            <input value={filter} onChange={e => setFilter(e.target.value)} placeholder={t.pt.search} dir="auto" className="field ps-9" aria-label={t.pt.search} />
          </div>
          {partners === null && !error && <div className="space-y-2">{[0, 1, 2, 3, 4].map(i => <Skeleton key={i} className="h-12" />)}</div>}
          {partners?.length === 0 && <EmptyState icon={Handshake} title={t.pt.none} />}
          <ul className="-mx-1 min-h-0 flex-1 space-y-1 overflow-y-auto px-1">
            {shown?.map(p => {
              const on = selected === p.name
              return (
                <li key={p.name}>
                  <button onClick={() => setSelected(p.name)} aria-current={on ? 'true' : undefined}
                    className={`w-full rounded-xl px-3 py-2.5 text-start transition ${on ? 'bg-gradient-to-br from-brand-600 to-brand-800 text-white shadow-[0_10px_24px_-14px_rgb(92_16_21/0.9)]' : 'hover:bg-white/80'}`}>
                    <span className="block text-sm font-medium"><bdi>{label(p)}</bdi></span>
                    <span className={`mt-0.5 flex flex-wrap gap-x-2 text-xs ${on ? 'text-white/75' : 'text-stone-500'}`}>
                      <span>{p.documents} {t.pt.docs}</span>
                      {p.minutes > 0 && <span>· {p.minutes} {t.pt.minutes}</span>}
                      {p.awaitingReply > 0 && <span>· {p.awaitingReply} {t.pt.awaiting}</span>}
                      <span className="tabular-nums">· {fmtDate(p.lastDate)}</span>
                    </span>
                  </button>
                </li>
              )
            })}
          </ul>
        </div>

        <div className="glass flex min-h-0 flex-col overflow-y-auto p-5 md:max-h-[calc(100dvh-12rem)] md:p-6">
          <ErrorText error={error} />
          {!trail && !error && partners !== null && partners.length > 0 && <Skeleton className="h-40" />}
          {trail && (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <span className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-brand-100 text-brand-700 ring-1 ring-brand-600/10"><Handshake className="h-5 w-5" aria-hidden="true" /></span>
                  <div>
                    <h2 className="text-xl font-semibold"><bdi>{label(trail)}</bdi></h2>
                    {trail.aliases.length > 1 && (
                      <p className="text-xs text-stone-500">{t.pt.alsoKnown}: <bdi>{trail.aliases.filter(a => a !== label(trail)).join(' · ')}</bdi></p>
                    )}
                  </div>
                </div>
                <button onClick={() => onAsk(t.pt.askQ.replace('{name}', label(trail)))} className="btn btn-primary">
                  <Sparkles className="h-4 w-4" aria-hidden="true" />{t.pt.ask}
                </button>
              </div>

              <dl className="mt-5 grid grid-cols-3 gap-2 text-center">
                {([[t.pt.letters, trail.documents.filter(d => d.docType === 'letter').length], [t.pt.minutes, trail.documents.filter(d => d.docType === 'minutes').length],
                  [t.pt.span, `${fmtDate(trail.documents[0]?.docDate).slice(0, 7)} → ${fmtDate(trail.documents[trail.documents.length - 1]?.docDate).slice(0, 7)}`]] as const).map(([k, v]) => (
                  <div key={k} className="rounded-2xl bg-white/70 px-3 py-2.5 ring-1 ring-brand-800/[0.06]">
                    <dd className="font-semibold tabular-nums" dir="ltr">{v}</dd>
                    <dt className="text-xs text-stone-500">{k}</dt>
                  </div>
                ))}
              </dl>
              <p className="mt-3 rounded-xl bg-brand-50/70 px-3 py-2 text-xs text-brand-800 ring-1 ring-brand-600/10">{t.pt.evidenceNote}</p>

              <ol ref={timeline} className="relative mt-6 space-y-4 ps-8 before:absolute before:inset-y-2 before:start-[11px] before:w-0.5 before:rounded-full before:bg-gradient-to-b before:from-brand-300 before:to-brand-100">
                {trail.documents.map(d => {
                  const Icon = d.docType === 'minutes' ? NotebookPen : d.direction === 'incoming' ? ArrowDownLeft : ArrowUpRight
                  const tone = d.docType === 'minutes' ? 'bg-violet-600' : d.direction === 'incoming' ? 'bg-sky-700' : 'bg-brand-600'
                  return (
                    <li key={d.id} data-reveal className="relative">
                      <span aria-hidden="true" className={`absolute -start-8 top-3 grid h-6 w-6 place-items-center rounded-full text-white ring-4 ring-white/90 ${tone}`}><Icon className="h-3 w-3 rtl:-scale-x-100" /></span>
                      <button onClick={() => onOpen(d.id)} className="lift block w-full rounded-2xl bg-white/75 p-4 text-start ring-1 ring-brand-800/[0.07] hover:bg-white">
                        <span className="flex flex-wrap items-center gap-1.5 text-xs text-stone-500">
                          <span className="font-semibold tabular-nums text-ink">{fmtDate(d.docDate)}</span>
                          <span className="chip bg-stone-100 text-stone-600">{t.pt.types[d.docType ?? ''] ?? d.docType}</span>
                          {d.direction && <span className="chip bg-stone-100 text-stone-600">{d.direction === 'incoming' ? t.pt.incoming : t.pt.outgoing}</span>}
                          <StatusBadge status={d.status} />
                          <LevelBadge level={d.classificationLevel} />
                          {d.externalRef && <span dir="ltr" className="font-mono">{d.externalRef}</span>}
                          {d.replyStatus === 'pending' && <span className="chip bg-sky-50 text-sky-800 ring-1 ring-inset ring-sky-600/20">{t.fu.confirmed}</span>}
                        </span>
                        <span className="mt-1.5 block font-medium"><bdi>{d.title}</bdi></span>
                        {d.excerpt !== d.title && <span className="mt-1 block text-sm leading-relaxed text-stone-600" dir="auto">{d.excerpt ?? <span className="text-stone-400">{t.pt.noExcerpt}</span>}</span>}
                        {d.ocrConfidence != null && d.ocrConfidence < 0.6 && <span className="mt-2 block"><Warn>{t.flags.low_ocr_confidence}</Warn></span>}
                      </button>
                    </li>
                  )
                })}
              </ol>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
