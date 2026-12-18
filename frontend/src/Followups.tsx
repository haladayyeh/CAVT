import { AlarmClock, ArrowDownLeft, ArrowUpRight, CircleCheckBig, CircleHelp, Inbox } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, type Followup, type Session } from './api'
import { useLang } from './i18n'
import { useReveal } from './motion'
import { EmptyState, ErrorText, PageHeader, Skeleton, Warn, fmtDate } from './ui'

type Filter = 'all' | 'confirmed' | 'uncertain' | 'overdue'
type Sort = 'due' | 'date'

// Use case 04: which correspondence needs follow-up. Only letters this user may see (filtered by the API);
// the filters and sorting below only rearrange that list.
export function Followups({ session, onOpen }: { session: Session; onOpen: (id: string) => void }) {
  const { t } = useLang()
  const [items, setItems] = useState<Followup[] | null>(null)
  const [error, setError] = useState('')
  const [filter, setFilter] = useState<Filter>('all')
  const [sort, setSort] = useState<Sort>('due')
  const root = useRef<HTMLDivElement>(null)
  const list = useRef<HTMLUListElement>(null)
  useEffect(() => { api.followups(session).then(setItems).catch(e => setError(String(e.message ?? e))) }, [session])
  useReveal(root, [items !== null])
  useReveal(list, [filter, sort])

  const counts = {
    all: items?.length ?? 0,
    confirmed: items?.filter(f => f.certainty === 'confirmed_pending').length ?? 0,
    uncertain: items?.filter(f => f.certainty === 'uncertain_status').length ?? 0,
    overdue: items?.filter(f => f.overdue).length ?? 0,
  }
  const shown = (items ?? [])
    .filter(f => filter === 'all' || (filter === 'confirmed' ? f.certainty === 'confirmed_pending' : filter === 'uncertain' ? f.certainty === 'uncertain_status' : f.overdue))
    .sort((a, b) => sort === 'date'
      ? (b.document.docDate ?? '').localeCompare(a.document.docDate ?? '')
      : (a.daysLeft ?? 9999) - (b.daysLeft ?? 9999))

  const tabs: [Filter, string][] = [['all', t.fu.all], ['confirmed', t.fu.confirmed], ['uncertain', t.fu.uncertain], ['overdue', t.fu.overdue]]

  return (
    <div ref={root} className="flex min-h-0 flex-1 flex-col">
      <PageHeader eyebrow={t.fu.eyebrow} title={t.fu.title} subtitle={t.fu.hint} />
      <div data-reveal className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div role="tablist" aria-label={t.fu.title} className="glass flex gap-1 rounded-2xl p-1">
          {tabs.map(([k, label]) => (
            <button key={k} role="tab" aria-selected={filter === k} onClick={() => setFilter(k)}
              className={`flex items-center gap-2 rounded-xl px-3 py-1.5 text-sm transition ${filter === k ? 'bg-ink text-white shadow' : 'text-stone-600 hover:bg-white/80'}`}>
              {label}<span className={`rounded-full px-1.5 text-xs tabular-nums ${filter === k ? 'bg-white/20' : 'bg-stone-100'}`}>{counts[k]}</span>
            </button>
          ))}
        </div>
        <label className="label flex-row items-center gap-2">
          {t.ex.sort}
          <select value={sort} onChange={e => setSort(e.target.value as Sort)} className="field w-auto py-1.5">
            <option value="due">{t.fu.byDue}</option><option value="date">{t.ex.byDate}</option>
          </select>
        </label>
      </div>

      <ErrorText error={error} />
      {items === null && !error && <div className="space-y-3">{[0, 1, 2, 3].map(i => <Skeleton key={i} className="h-20" />)}</div>}
      {items && shown.length === 0 && <div className="glass"><EmptyState icon={CircleCheckBig} title={t.fu.none} /></div>}
      <ul ref={list} className="space-y-3">
        {shown.map(f => {
          const d = f.document
          const confirmed = f.certainty === 'confirmed_pending'
          const bar = f.overdue ? 'bg-brand-600' : confirmed ? 'bg-sky-600' : 'bg-orange-400'
          const soon = !f.overdue && f.daysLeft != null && f.daysLeft <= 7
          return (
            <li key={d.id} data-reveal>
              <button onClick={() => onOpen(d.id)} className="glass lift relative flex w-full flex-wrap items-center gap-4 overflow-hidden p-4 ps-6 text-start">
                <span aria-hidden="true" className={`absolute inset-y-0 start-0 w-1.5 ${bar}`} />
                <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl ${d.direction === 'outgoing' ? 'bg-brand-50 text-brand-700' : 'bg-sky-50 text-sky-700'}`}>
                  {d.direction === 'outgoing' ? <ArrowUpRight className="h-5 w-5 rtl:-scale-x-100" aria-hidden="true" /> : <ArrowDownLeft className="h-5 w-5 rtl:-scale-x-100" aria-hidden="true" />}
                </span>
                <span className="min-w-0 flex-1">
                  <b className="block font-medium"><bdi>{d.title}</bdi></b>
                  <span className="mt-0.5 flex flex-wrap gap-x-2 text-xs text-stone-500">
                    {d.externalRef && <span dir="ltr" className="font-mono">{d.externalRef}</span>}
                    {d.correspondent && <bdi>{d.correspondent}</bdi>}
                    <span className="tabular-nums">{fmtDate(d.docDate)}</span>
                  </span>
                </span>
                <span className="flex flex-wrap items-center gap-1.5">
                  {confirmed
                    ? <span className="chip bg-sky-50 text-sky-800 ring-1 ring-inset ring-sky-600/20"><Inbox className="h-3 w-3" aria-hidden="true" />{t.fu.confirmed}</span>
                    : <span className="chip bg-orange-50 text-orange-800 ring-1 ring-inset ring-orange-600/25" title={t.fu.uncertainWhy}><CircleHelp className="h-3 w-3" aria-hidden="true" />{t.fu.uncertain}</span>}
                  {f.lowOcr && <Warn>{t.flags.low_ocr_confidence}</Warn>}
                  {f.overdue && <span className="chip bg-brand-600 text-white"><span className="pulse-dot h-1.5 w-1.5 rounded-full bg-white text-white/60" />{t.fu.overdue}</span>}
                  {d.dueDate && !f.overdue && (
                    <span className={`chip ring-1 ring-inset ${soon ? 'bg-amber-50 text-amber-800 ring-amber-600/25' : 'bg-white text-stone-600 ring-brand-800/10'}`}>
                      <AlarmClock className="h-3 w-3" aria-hidden="true" />{t.fu.due} {fmtDate(d.dueDate)} · {f.daysLeft} {t.fu.daysLeft}
                    </span>
                  )}
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </div>
  )
}
