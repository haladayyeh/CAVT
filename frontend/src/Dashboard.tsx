import { useEffect, useRef, useState } from 'react'
import { api, type Dashboard as Data, type Session } from './api'
import { useLang } from './i18n'
import { useGrowBars, useReveal } from './motion'
import { Card, ErrorText, StatusBadge, fmtDate } from './ui'

type Nav = 'ask' | 'docs' | 'followups' | 'filing' | 'approvals'

export function Dashboard({ session, onOpen, go }: { session: Session; onOpen: (id: string) => void; go: (tab: Nav) => void }) {
  const { t, lang } = useLang()
  const [data, setData] = useState<Data | null>(null)
  const [error, setError] = useState('')
  const root = useRef<HTMLDivElement>(null)
  useEffect(() => { api.dashboard(session).then(setData).catch(e => setError(String(e.message ?? e))) }, [session])
  useReveal(root, [data !== null])
  useGrowBars(root, [data !== null])

  if (error) return <ErrorText error={error} />
  if (!data) return <div className="grid gap-4 sm:grid-cols-4">{[0, 1, 2, 3].map(i => <div key={i} className="h-24 animate-pulse rounded-xl bg-slate-200/60" />)}</div>

  const tt = data.totals
  const maxDept = Math.max(1, ...data.byDepartment.map(d => d.count))
  const statuses: [string, number, string][] = [
    ['approved', tt.approved, 'bg-emerald-500'], ['draft', tt.drafts, 'bg-amber-400'],
    ['superseded', tt.superseded, 'bg-slate-400'], ['unknown', tt.unconfirmed, 'bg-orange-400'],
  ]
  const num = (n: number) => n.toLocaleString('en-US')   // Latin digits in both languages, as in the source documents

  return (
    <div ref={root} className="min-h-0 flex-1 space-y-4 overflow-y-auto pb-4" style={{ ['--bar-origin' as string]: lang === 'ar' ? 'right' : 'left' }}>
      <div data-reveal className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight">{t.dash.hello}{lang === 'ar' ? '، ' : ', '}{session.displayName.split(' · ')[lang === 'ar' ? 0 : 1] ?? session.displayName}</h2>
          <p className="text-sm text-slate-500">{t.dash.scopeNote}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => go('ask')} className="rounded-lg bg-slate-900 px-3 py-1.5 text-sm text-white hover:bg-slate-700">{t.tabAsk}</button>
          <button onClick={() => go('docs')} className="rounded-lg border bg-white px-3 py-1.5 text-sm hover:bg-slate-50">{t.tabDocs}</button>
          {session.role !== 'student' && <button onClick={() => go('filing')} className="rounded-lg border bg-white px-3 py-1.5 text-sm hover:bg-slate-50">{t.tabFiling}</button>}
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat value={tt.documents} label={t.dash.visible} strong />
        <Stat value={tt.diwan} label={t.dash.diwan} />
        <Stat value={tt.folders} label={t.dash.folders} />
        <button data-reveal onClick={() => go('followups')} className="text-start">
          <Card className="h-full transition hover:ring-sky-300">
            <div className="text-3xl font-semibold tabular-nums" data-count={data.followups.total}>{num(data.followups.total)}</div>
            <div className="text-sm text-slate-500">{t.dash.followups}</div>
            <div className="mt-1 flex flex-wrap gap-2 text-xs">
              <span className="rounded bg-sky-100 px-1.5 text-sky-800">{data.followups.confirmed} {t.dash.confirmed}</span>
              <span className="rounded bg-orange-100 px-1.5 text-orange-800">{data.followups.total - data.followups.confirmed} {t.dash.uncertain}</span>
              {data.followups.overdue > 0 && <span className="rounded bg-red-100 px-1.5 text-red-700">{data.followups.overdue} {t.dash.overdue}</span>}
            </div>
          </Card>
        </button>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2" >
          <div data-reveal>
            <h3 className="mb-3 font-semibold">{t.dash.byDept}</h3>
            {data.byDepartment.length === 0 && <p className="text-sm text-slate-400">{t.dash.empty}</p>}
            <ul className="space-y-2">
              {data.byDepartment.map(d => (
                <li key={d.key} className="grid grid-cols-[9rem_1fr_2.5rem] items-center gap-3 text-sm">
                  <span className="truncate text-slate-600">{t.depts[d.key] ?? d.key}</span>
                  <span className="h-2.5 overflow-hidden rounded-full bg-slate-100">
                    <span data-bar className="block h-full rounded-full bg-sky-600" style={{ width: `${(d.count / maxDept) * 100}%` }} />
                  </span>
                  <span className="text-end tabular-nums text-slate-500">{num(d.count)}</span>
                </li>
              ))}
            </ul>
          </div>
        </Card>
        <Card>
          <div data-reveal>
            <h3 className="mb-3 font-semibold">{t.dash.status}</h3>
            <div className="mb-3 flex h-3 overflow-hidden rounded-full bg-slate-100">
              {statuses.filter(([, n]) => n > 0).map(([k, n, c]) => (
                <span key={k} data-bar className={c} style={{ width: `${(n / Math.max(1, tt.documents)) * 100}%` }} title={`${t.status[k]}: ${n}`} />
              ))}
            </div>
            <ul className="space-y-1.5 text-sm">
              {statuses.map(([k, n, c]) => (
                <li key={k} className="flex items-center justify-between">
                  <span className="flex items-center gap-2"><span className={`h-2.5 w-2.5 rounded-full ${c}`} />{t.status[k]}</span>
                  <span className="tabular-nums text-slate-500">{num(n)}</span>
                </li>
              ))}
              {tt.lowOcr > 0 && <li className="pt-1 text-xs text-amber-700">⚠ {tt.lowOcr} {t.dash.lowOcr}</li>}
            </ul>
            <button onClick={() => go('approvals')} className="mt-4 w-full rounded-lg border px-3 py-2 text-start text-sm hover:bg-slate-50">
              <b className="tabular-nums">{data.approvals.toReview}</b> {t.dash.toReview}
              {data.approvals.mine > 0 && <span className="block text-xs text-slate-500">{data.approvals.mine} {t.dash.mine}</span>}
            </button>
          </div>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <div data-reveal>
            <h3 className="mb-2 font-semibold">{t.dash.recent}</h3>
            <ul className="divide-y">
              {data.recentDocuments.map(d => (
                <li key={d.id}>
                  <button onClick={() => onOpen(d.id)} className="flex w-full items-center justify-between gap-2 py-2 text-start hover:text-sky-700">
                    <span className="min-w-0">
                      <span dir="auto" className="block truncate font-medium">{d.title}</span>
                      <span className="text-xs text-slate-500">{t.ex.sources[d.source] ?? d.source}{d.department && ` · ${t.depts[d.department] ?? d.department}`}{d.docDate && ` · ${fmtDate(d.docDate)}`}</span>
                    </span>
                    <StatusBadge status={d.status} />
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </Card>
        <Card>
          <div data-reveal>
            <h3 className="mb-2 font-semibold">{t.dash.activity}</h3>
            {data.recentActivity.length === 0 && <p className="text-sm text-slate-400">{t.dash.empty}</p>}
            <ol className="relative space-y-3 border-s border-slate-200 ps-4">
              {data.recentActivity.map((a, i) => (
                <li key={i} className="text-sm">
                  <span className="absolute -start-1 mt-1.5 h-2 w-2 rounded-full bg-slate-300" />
                  <b>{a.username}</b> {t.actions[a.action] ?? a.action}
                  <span className="block text-xs tabular-nums text-slate-400">{new Date(a.at).toLocaleString(lang === 'ar' ? 'ar-JO-u-nu-latn' : 'en-GB')}</span>
                </li>
              ))}
            </ol>
          </div>
        </Card>
      </div>
    </div>
  )
}

function Stat({ value, label, strong }: { value: number; label: string; strong?: boolean }) {
  return (
    <div data-reveal className={`h-full rounded-xl p-4 shadow-sm ring-1 ${strong ? 'bg-slate-900 text-white ring-slate-900' : 'bg-white ring-slate-200'}`}>
      <div className="text-3xl font-semibold tabular-nums" data-count={value}>{value.toLocaleString('en-US')}</div>
      <div className={`text-sm ${strong ? 'text-slate-300' : 'text-slate-500'}`}>{label}</div>
    </div>
  )
}
