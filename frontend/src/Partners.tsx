import { useEffect, useRef, useState } from 'react'
import { api, type Partner, type PartnerTrail, type Session } from './api'
import { useLang } from './i18n'
import { useReveal } from './motion'
import { Card, ErrorText, LevelBadge, StatusBadge, Warn, fmtDate } from './ui'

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
    <div className="grid min-h-0 flex-1 gap-4 md:grid-cols-[18rem_1fr]">
      <Card className="flex min-h-0 flex-col gap-3">
        <div>
          <h2 className="font-semibold">{t.pt.title}</h2>
          <p className="text-xs text-slate-500">{t.pt.hint}</p>
        </div>
        <input value={filter} onChange={e => setFilter(e.target.value)} placeholder={t.pt.search} dir="auto"
          className="rounded-lg border px-3 py-1.5 text-sm" aria-label={t.pt.search} />
        {partners?.length === 0 && <p className="text-sm text-slate-400">{t.pt.none}</p>}
        <ul className="-mx-2 min-h-0 flex-1 space-y-0.5 overflow-y-auto">
          {shown?.map(p => (
            <li key={p.name}>
              <button onClick={() => setSelected(p.name)} aria-current={selected === p.name ? 'true' : undefined}
                className={`w-full rounded-lg px-2 py-1.5 text-start transition ${selected === p.name ? 'bg-slate-900 text-white' : 'hover:bg-slate-100'}`}>
                <span className="block text-sm font-medium"><bdi>{label(p)}</bdi></span>
                <span className={`text-xs ${selected === p.name ? 'text-slate-300' : 'text-slate-500'}`}>
                  {p.documents} {t.pt.docs}{p.minutes > 0 && ` · ${p.minutes} ${t.pt.minutes}`}
                  {p.awaitingReply > 0 && ` · ${p.awaitingReply} ${t.pt.awaiting}`} · {t.pt.last} {fmtDate(p.lastDate)}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </Card>

      <Card className="flex min-h-0 flex-col gap-3 overflow-y-auto">
        <ErrorText error={error} />
        {!trail && !error && <p className="text-sm text-slate-400">{partners?.length ? t.pt.pick : ''}</p>}
        {trail && (
          <>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h3 className="text-lg font-semibold" dir="auto">{label(trail)}</h3>
                {trail.aliases.length > 1 && (
                  <p className="text-xs text-slate-500">{t.pt.alsoKnown}: <span dir="auto">{trail.aliases.filter(a => a !== label(trail)).join(' · ')}</span></p>
                )}
              </div>
              <button onClick={() => onAsk(t.pt.askQ.replace('{name}', label(trail)))}
                className="rounded-lg bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-700">{t.pt.ask}</button>
            </div>
            <p className="text-xs text-slate-500">{t.pt.evidenceNote}</p>
            <ol ref={timeline} className="relative space-y-3 border-s-2 border-slate-200 ps-5">
              {trail.documents.map(d => (
                <li key={d.id} data-reveal className="relative">
                  <span aria-hidden="true" className={`absolute -start-[1.72rem] top-1.5 h-3 w-3 rounded-full ring-4 ring-white ${d.docType === 'minutes' ? 'bg-violet-500' : d.direction === 'incoming' ? 'bg-sky-500' : 'bg-emerald-500'}`} />
                  <div className="flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                    <span className="font-medium tabular-nums text-slate-700">{fmtDate(d.docDate)}</span>
                    <span className="rounded bg-slate-100 px-1.5 py-0.5">{t.pt.types[d.docType ?? ''] ?? d.docType}</span>
                    {d.direction && <span className="rounded bg-slate-100 px-1.5 py-0.5">{d.direction === 'incoming' ? t.pt.incoming : t.pt.outgoing}</span>}
                    <StatusBadge status={d.status} />
                    <LevelBadge level={d.classificationLevel} />
                    {d.externalRef && <span dir="ltr" className="font-mono">{d.externalRef}</span>}
                    {d.replyStatus === 'pending' && <span className="rounded bg-sky-100 px-1.5 py-0.5 text-sky-800">{t.fu.confirmed}</span>}
                  </div>
                  <button onClick={() => onOpen(d.id)} className="mt-1 text-start font-medium hover:underline" dir="auto">{d.title}</button>
                  {d.excerpt !== d.title && <p className="mt-0.5 text-sm text-slate-600" dir="auto">{d.excerpt ?? <span className="text-slate-400">{t.pt.noExcerpt}</span>}</p>}
                  {d.ocrConfidence != null && d.ocrConfidence < 0.6 && <div className="mt-1"><Warn>{t.flags.low_ocr_confidence}</Warn></div>}
                </li>
              ))}
            </ol>
          </>
        )}
      </Card>
    </div>
  )
}
