import { useEffect, useState } from 'react'
import { api, type AuditEntry, type Metrics, type Session } from './api'
import { useLang } from './i18n'
import { Card, ErrorText } from './ui'

// Admin only: who asked what, what was retrieved, what was proposed and who approved. Plus live response times.
export function Audit({ session }: { session: Session }) {
  const { t } = useLang()
  const [rows, setRows] = useState<AuditEntry[]>([])
  const [metrics, setMetrics] = useState<Metrics | null>(null)
  const [user, setUser] = useState('')
  const [action, setAction] = useState('')
  const [error, setError] = useState('')
  const load = () => {
    api.audit(session, user || undefined, action || undefined).then(setRows).catch(e => setError(String(e.message ?? e)))
    api.metrics(session).then(setMetrics).catch(() => {})
  }
  useEffect(() => { load() }, [session])  // eslint-disable-line react-hooks/exhaustive-deps

  const sec = (ms?: number) => ms == null ? '–' : ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      {metrics && (
        <Card>
          <h2 className="mb-2 font-semibold">{t.au.metrics}</h2>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            {[[metrics.answers, t.au.answers], [sec(metrics.p50Ms), t.au.p50], [sec(metrics.p95Ms), t.au.p95], [sec(metrics.maxMs), t.au.max], [metrics.users, t.au.users]]
              .map(([v, l]) => (
                <div key={String(l)} className="rounded-lg bg-slate-50 p-3">
                  <div className="text-2xl font-semibold tabular-nums">{v}</div>
                  <div className="text-xs text-slate-500">{l}</div>
                </div>
              ))}
          </div>
        </Card>
      )}
      <Card className="flex min-h-0 flex-1 flex-col">
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <h2 className="me-auto font-semibold">{t.au.log}</h2>
          <input className="rounded border px-2 py-1 text-sm" placeholder={t.au.filterUser} value={user} onChange={e => setUser(e.target.value)} />
          <input className="rounded border px-2 py-1 text-sm" placeholder={t.au.filterAction} value={action} onChange={e => setAction(e.target.value)} />
          <button onClick={load} className="rounded border px-3 py-1 text-sm hover:bg-slate-50">{t.au.refresh}</button>
        </div>
        <ErrorText error={error} />
        <div className="min-h-0 flex-1 overflow-auto">
          <table className="w-full text-start text-xs">
            <thead className="sticky top-0 bg-white text-slate-500">
              <tr><th className="p-1 text-start">{t.au.at}</th><th className="p-1 text-start">{t.au.user}</th><th className="p-1 text-start">{t.au.action}</th><th className="p-1 text-start">{t.au.details}</th></tr>
            </thead>
            <tbody>
              {rows.map(r => (
                <tr key={r.id} className="border-t align-top">
                  <td className="whitespace-nowrap p-1 tabular-nums">{new Date(r.at).toLocaleString('en-GB')}</td>
                  <td className="p-1">{r.username}</td>
                  <td className="p-1 font-medium">{r.action}</td>
                  <td dir="auto" className="max-w-xl truncate p-1 font-mono text-slate-500" title={r.details}>{r.details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
