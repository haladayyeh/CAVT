import { ArrowUpRight, Building, ClipboardCheck, FileStack, FolderTree, Inbox, MessagesSquare, ScanText, TimerReset, Upload } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { Tab } from './App'
import { api, type Dashboard as Data, type Session } from './api'
import { useLang } from './i18n'
import { useGrowBars, useReveal } from './motion'
import { Card, EmptyState, ErrorText, PageHeader, SectionTitle, Skeleton, StatusBadge, fmtDate } from './ui'

const num = (n: number) => n.toLocaleString('en-US')   // Latin digits in both languages, as in the source documents

export function Dashboard({ session, onOpen, go }: { session: Session; onOpen: (id: string) => void; go: (tab: Tab) => void }) {
  const { t, lang } = useLang()
  const [data, setData] = useState<Data | null>(null)
  const [error, setError] = useState('')
  const root = useRef<HTMLDivElement>(null)
  useEffect(() => { api.dashboard(session).then(setData).catch(e => setError(String(e.message ?? e))) }, [session])
  useReveal(root, [data !== null])
  useGrowBars(root, [data !== null])

  const [today] = useState(() => new Date())
  const first = session.displayName.split(' · ')[lang === 'ar' ? 0 : 1] ?? session.displayName
  const header = (
    <PageHeader eyebrow={today.toLocaleDateString(lang === 'ar' ? 'ar-JO-u-nu-latn' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'long' })}
      title={<>{t.dash.hello}{lang === 'ar' ? '، ' : ', '}{first}</>} subtitle={t.dash.scopeNote}
      actions={<>
        <button onClick={() => go('ask')} className="btn btn-primary"><MessagesSquare className="h-4 w-4" aria-hidden="true" />{t.tabAsk}</button>
        <button onClick={() => go('docs')} className="btn btn-ghost">{t.tabDocs}</button>
        {session.role !== 'student' && <button onClick={() => go('filing')} className="btn btn-ghost"><Upload className="h-4 w-4" aria-hidden="true" />{t.tabFiling}</button>}
      </>} />
  )

  if (error) return <div ref={root}>{header}<ErrorText error={error} /></div>
  if (!data) return (
    <div ref={root}>{header}
      <div className="grid gap-4 lg:grid-cols-3"><Skeleton className="h-44 lg:col-span-2" /><Skeleton className="h-44" /></div>
      <div className="mt-4 grid gap-4 lg:grid-cols-3"><Skeleton className="h-64 lg:col-span-2" /><Skeleton className="h-64" /></div>
    </div>
  )

  const tt = data.totals
  const maxDept = Math.max(1, ...data.byDepartment.map(d => d.count))
  const statuses: [string, number, string][] = [
    ['approved', tt.approved, '#047857'], ['draft', tt.drafts, '#d97706'],
    ['superseded', tt.superseded, '#a8a29e'], ['unknown', tt.unconfirmed, '#ea580c'],
  ]
  const uncertain = data.followups.total - data.followups.confirmed

  return (
    <div ref={root} className="space-y-4 pb-6" style={{ ['--bar-origin' as string]: lang === 'ar' ? 'right' : 'left' }}>
      {header}

      <div className="grid gap-4 lg:grid-cols-3">
        {/* The one solid surface of the page: how much this person can see, and from where. */}
        <section data-reveal className="surface-brand relative overflow-hidden p-6 lg:col-span-2">
          <div aria-hidden="true" className="pointer-events-none absolute inset-0 opacity-40 [background:radial-gradient(rgb(255_255_255/0.22)_1px,transparent_1.3px)_0_0/22px_22px] [mask-image:linear-gradient(to_left,black,transparent_70%)] rtl:[mask-image:linear-gradient(to_right,black,transparent_70%)]" />
          <div className="relative flex flex-wrap items-end justify-between gap-6">
            <div>
              <p className="text-sm text-white/70">{t.dash.visible}</p>
              <p className="mt-1 text-6xl font-semibold tracking-tight tabular-nums" data-count={tt.documents}>{num(tt.documents)}</p>
            </div>
            <dl className="grid grid-cols-3 gap-3 text-sm">
              {([[t.dash.diwan, tt.diwan, Inbox], [t.dash.folders, tt.folders, FolderTree], [t.dash.uploads, tt.uploads, Upload]] as const).map(([label, n, Icon]) => (
                <div key={label} className="rounded-2xl bg-white/10 px-4 py-3 ring-1 ring-white/15 backdrop-blur-sm">
                  <Icon className="mb-2 h-4 w-4 text-white/70" aria-hidden="true" />
                  <dd className="text-2xl font-semibold tabular-nums" data-count={n}>{num(n)}</dd>
                  <dt className="text-xs text-white/70">{label}</dt>
                </div>
              ))}
            </dl>
          </div>
          {tt.lowOcr > 0 && <p className="relative mt-5 inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs ring-1 ring-white/15"><ScanText className="h-3.5 w-3.5" aria-hidden="true" />{tt.lowOcr} {t.dash.lowOcr}</p>}
        </section>

        <div className="grid gap-4">
          <button data-reveal onClick={() => go('followups')} className="glass lift group p-5 text-start">
            <div className="flex items-start justify-between">
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-sky-50 text-sky-700 ring-1 ring-sky-600/15"><TimerReset className="h-4.5 w-4.5" aria-hidden="true" /></span>
              <ArrowUpRight className="h-4 w-4 text-stone-400 transition group-hover:text-brand-600 rtl:-scale-x-100" aria-hidden="true" />
            </div>
            <p className="mt-3 text-3xl font-semibold tabular-nums" data-count={data.followups.total}>{num(data.followups.total)}</p>
            <p className="text-sm text-stone-500">{t.dash.followups}</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              <span className="chip bg-sky-50 text-sky-800 ring-1 ring-inset ring-sky-600/20">{data.followups.confirmed} {t.dash.confirmed}</span>
              <span className="chip bg-orange-50 text-orange-800 ring-1 ring-inset ring-orange-600/20">{uncertain} {t.dash.uncertain}</span>
              {data.followups.overdue > 0 && <span className="chip bg-brand-50 text-brand-700 ring-1 ring-inset ring-brand-600/20"><span className="pulse-dot h-1.5 w-1.5 rounded-full bg-brand-600" />{data.followups.overdue} {t.dash.overdue}</span>}
            </div>
          </button>
          <button data-reveal onClick={() => go('approvals')} className="glass lift group flex items-center gap-4 p-5 text-start">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-brand-100 text-brand-700"><ClipboardCheck className="h-4.5 w-4.5" aria-hidden="true" /></span>
            <span className="min-w-0 flex-1">
              <span className="block text-sm"><b className="text-lg tabular-nums">{data.approvals.toReview}</b> {t.dash.toReview}</span>
              {data.approvals.mine > 0 && <span className="block text-xs text-stone-500">{data.approvals.mine} {t.dash.mine}</span>}
            </span>
            <ArrowUpRight className="h-4 w-4 text-stone-400 transition group-hover:text-brand-600 rtl:-scale-x-100" aria-hidden="true" />
          </button>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <div data-reveal>
            <SectionTitle icon={Building}>{t.dash.byDept}</SectionTitle>
            {data.byDepartment.length === 0 && <p className="text-sm text-stone-400">{t.dash.empty}</p>}
            <ul className="space-y-3">
              {data.byDepartment.map(d => (
                <li key={d.key} className="grid grid-cols-[minmax(7rem,11rem)_1fr_2.5rem] items-center gap-3 text-sm">
                  <span className="truncate text-stone-600">{t.depts[d.key] ?? d.key}</span>
                  <span className="h-2 overflow-hidden rounded-full bg-brand-800/[0.06]">
                    <span data-bar className="block h-full rounded-full bg-gradient-to-r from-brand-500 to-brand-700 rtl:bg-gradient-to-l" style={{ width: `${(d.count / maxDept) * 100}%` }} />
                  </span>
                  <span className="text-end font-medium tabular-nums">{num(d.count)}</span>
                </li>
              ))}
            </ul>
          </div>
        </Card>
        <Card>
          <div data-reveal>
            <SectionTitle icon={FileStack}>{t.dash.status}</SectionTitle>
            <div className="flex items-center gap-5">
              <StatusRing total={tt.documents} parts={statuses} />
              <ul className="flex-1 space-y-2 text-sm">
                {statuses.map(([k, n, c]) => (
                  <li key={k} className="flex items-center justify-between gap-2">
                    <span className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full" style={{ background: c }} />{t.status[k]}</span>
                    <span className="font-medium tabular-nums">{num(n)}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <div data-reveal>
            <SectionTitle icon={FileStack} action={<button onClick={() => go('docs')} className="btn btn-quiet btn-sm">{t.dash.all}</button>}>{t.dash.recent}</SectionTitle>
            {data.recentDocuments.length === 0 && <EmptyState icon={FileStack} title={t.dash.empty} />}
            <ul className="-mx-2">
              {data.recentDocuments.map(d => (
                <li key={d.id}>
                  <button onClick={() => onOpen(d.id)} className="flex w-full items-center justify-between gap-3 rounded-xl px-2 py-2.5 text-start transition hover:bg-white/80">
                    <span className="min-w-0">
                      <span className="block truncate font-medium"><bdi>{d.title}</bdi></span>
                      <span className="text-xs text-stone-500">{t.ex.sources[d.source] ?? d.source}{d.department && ` · ${t.depts[d.department] ?? d.department}`}{d.docDate && ` · ${fmtDate(d.docDate)}`}</span>
                    </span>
                    <StatusBadge status={d.status} />
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </Card>
        <Card className="lg:col-span-2">
          <div data-reveal>
            <SectionTitle icon={ClipboardCheck}>{t.dash.activity}</SectionTitle>
            {data.recentActivity.length === 0 && <p className="text-sm text-stone-400">{t.dash.empty}</p>}
            <ol className="relative space-y-4 ps-5 before:absolute before:inset-y-1 before:start-[5px] before:w-px before:bg-brand-800/10">
              {data.recentActivity.map((a, i) => (
                <li key={i} className="relative text-sm">
                  <span className={`absolute -start-5 top-1.5 h-[11px] w-[11px] rounded-full ring-4 ring-white/80 ${i === 0 ? 'bg-brand-600' : 'bg-brand-300'}`} />
                  <b className="font-medium">{a.username}</b> <span className="text-stone-600">{t.actions[a.action] ?? a.action}</span>
                  <span className="block text-xs tabular-nums text-stone-400">{new Date(a.at).toLocaleString(lang === 'ar' ? 'ar-JO-u-nu-latn' : 'en-GB')}</span>
                </li>
              ))}
            </ol>
          </div>
        </Card>
      </div>
    </div>
  )
}

// A ring split by status. Each arc draws itself in (data-ring, motion.ts).
function StatusRing({ total, parts }: { total: number; parts: [string, number, string][] }) {
  const r = 42, c = 2 * Math.PI * r
  const shown = parts.filter(([, n]) => n > 0)
  const lens = shown.map(([, n]) => (n / Math.max(1, total)) * c)
  const starts = lens.map((_, i) => lens.slice(0, i).reduce((a, b) => a + b, 0))
  return (
    <svg viewBox="0 0 100 100" className="h-28 w-28 shrink-0 -rotate-90" role="img" aria-label={parts.map(([k, n]) => `${k} ${n}`).join(', ')}>
      <circle cx="50" cy="50" r={r} fill="none" stroke="rgb(92 16 21 / 0.06)" strokeWidth="10" />
      {shown.map(([k, , color], i) => (
        <circle key={k} data-ring data-ring-len={c} cx="50" cy="50" r={r} fill="none" stroke={color} strokeWidth="10"
          strokeDasharray={`${Math.max(0, lens[i] - 1.5)} ${c}`} strokeDashoffset={-starts[i]} strokeLinecap="butt" />
      ))}
    </svg>
  )
}
