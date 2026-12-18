import { Activity, Gauge, RefreshCw, Search, Timer, Users } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, type AuditEntry, type Metrics, type Session } from './api'
import { useLang } from './i18n'
import { useReveal } from './motion'
import { EmptyState, ErrorText, PageHeader, Skeleton } from './ui'

// Admin only: who asked what, what was retrieved, what was proposed and who approved. Plus live response times.
export function Audit({ session }: { session: Session }) {
  const { t } = useLang()
  const [rows, setRows] = useState<AuditEntry[] | null>(null)
  const [metrics, setMetrics] = useState<Metrics | null>(null)
  const [user, setUser] = useState('')
  const [action, setAction] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const root = useRef<HTMLDivElement>(null)
  const table = useRef<HTMLTableSectionElement>(null)
  const load = () => Promise.all([
    api.audit(session, user || undefined, action || undefined).then(setRows).catch(e => setError(String(e.message ?? e))),
    api.metrics(session).then(setMetrics).catch(() => {}),
  ])
  const refresh = () => { setBusy(true); load().finally(() => setBusy(false)) }
  useEffect(() => { load() }, [session])  // eslint-disable-line react-hooks/exhaustive-deps
  useReveal(root, [metrics !== null])
  useReveal(table, [rows])

  const sec = (ms?: number) => ms == null ? '–' : ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`
  const tiles: [string | number, string, typeof Activity][] = metrics ? [
    [metrics.answers, t.au.answers, Activity], [sec(metrics.p50Ms), t.au.p50, Timer], [sec(metrics.p95Ms), t.au.p95, Gauge],
    [sec(metrics.maxMs), t.au.max, Gauge], [metrics.users, t.au.users, Users],
  ] : []
  return (
    <div ref={root} className="flex min-h-0 flex-1 flex-col gap-4 pb-6">
      <PageHeader eyebrow={t.au.eyebrow} title={t.tabAudit} subtitle={t.au.subtitle} />
      <div data-reveal className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {metrics ? tiles.map(([v, l, Icon], i) => (
          <div key={l} className={i === 2 ? 'surface-brand p-4' : 'glass p-4'}>
            <Icon className={`mb-2 h-4 w-4 ${i === 2 ? 'text-white/70' : 'text-brand-600'}`} aria-hidden="true" />
            <div className="text-2xl font-semibold tabular-nums">{v}</div>
            <div className={`text-xs ${i === 2 ? 'text-white/70' : 'text-stone-500'}`}>{l}</div>
          </div>
        )) : Array.from({ length: 5 }, (_, i) => <Skeleton key={i} className="h-24" />)}
      </div>
      <div data-reveal className="glass flex min-h-[20rem] flex-1 flex-col overflow-hidden">
        <form onSubmit={e => { e.preventDefault(); refresh() }} className="flex flex-wrap items-center gap-2 border-b border-brand-800/[0.06] p-4">
          <h2 className="me-auto font-semibold">{t.au.log}</h2>
          <div className="relative">
            <Search className="pointer-events-none absolute start-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-stone-400" aria-hidden="true" />
            <input className="field w-40 py-1.5 ps-8" placeholder={t.au.filterUser} aria-label={t.au.filterUser} value={user} onChange={e => setUser(e.target.value)} />
          </div>
          <input className="field w-40 py-1.5" placeholder={t.au.filterAction} aria-label={t.au.filterAction} value={action} onChange={e => setAction(e.target.value)} />
          <button type="submit" className="btn btn-ghost btn-sm py-2"><RefreshCw className={`h-3.5 w-3.5 ${busy ? 'animate-spin' : ''}`} aria-hidden="true" />{t.au.refresh}</button>
        </form>
        <ErrorText error={error} />
        <div className="min-h-0 flex-1 overflow-auto">
          {rows?.length === 0 && <EmptyState icon={Activity} title={t.dash.empty} />}
          <table className="w-full text-start text-xs">
            <thead className="sticky top-0 bg-white/85 text-stone-500 backdrop-blur-md">
              <tr className="border-b"><th className="px-4 py-2.5 text-start font-medium">{t.au.at}</th><th className="px-4 py-2.5 text-start font-medium">{t.au.user}</th><th className="px-4 py-2.5 text-start font-medium">{t.au.action}</th><th className="px-4 py-2.5 text-start font-medium">{t.au.details}</th></tr>
            </thead>
            <tbody ref={table}>
              {rows?.map(r => (
                <tr key={r.id} data-reveal className="border-b border-brand-800/[0.04] align-top hover:bg-white/70">
                  <td className="whitespace-nowrap px-4 py-2 tabular-nums text-stone-500">{new Date(r.at).toLocaleString('en-GB')}</td>
                  <td className="px-4 py-2 font-medium">{r.username}</td>
                  <td className="px-4 py-2"><span className={`chip ${r.action.includes('fail') || r.action.includes('reject') ? 'bg-brand-50 text-brand-700' : r.action.startsWith('action_') ? 'bg-emerald-50 text-emerald-800' : 'bg-stone-100 text-stone-700'}`}>{t.actions[r.action] ?? r.action}</span></td>
                  <td dir="auto" className="max-w-xl truncate px-4 py-2 font-mono text-stone-500" title={r.details}>{r.details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
