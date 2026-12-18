import { useEffect, useState } from 'react'
import { api, type FilingPayload, type FilingRule, type PendingAction, type Session } from './api'
import { DEPARTMENTS, useLang } from './i18n'
import { Card, Confidence, ErrorText, GuideRule, LevelBadge } from './ui'

const parse = (s?: string): FilingPayload => { try { return s ? JSON.parse(s) : {} } catch { return {} } }

// Human approval for every simulated write. The reviewer can approve, override any field, or reject.
export function Approvals({ session }: { session: Session }) {
  const { t } = useLang()
  const [items, setItems] = useState<PendingAction[]>([])
  const [rules, setRules] = useState<FilingRule[]>([])
  const [showDone, setShowDone] = useState(false)
  const [error, setError] = useState('')
  const load = () => api.actions(session, showDone ? 'all' : 'pending').then(setItems).catch(e => setError(String(e.message ?? e)))
  useEffect(() => { load() }, [showDone, session])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { api.rules(session).then(setRules).catch(() => {}) }, [session])

  const anyReviewable = items.some(a => a.canReview)
  return (
    <Card className="flex-1 space-y-3 overflow-y-auto">
      <div className="flex items-center justify-between">
        {!anyReviewable && session.role !== 'admin' ? <p className="text-sm text-slate-500">{t.ap.notReviewer}</p> : <span />}
        <label className="flex items-center gap-2 text-sm text-slate-600">
          <input type="checkbox" checked={showDone} onChange={e => setShowDone(e.target.checked)} /> {t.ap.showDone}
        </label>
      </div>
      <ErrorText error={error} />
      {items.length === 0 && <p className="text-sm text-slate-400">{t.ap.empty}</p>}
      {items.map(a => <ActionCard key={a.id} session={session} a={a} rules={rules} onDone={load} onError={setError} />)}
    </Card>
  )
}

function ActionCard({ session, a, rules, onDone, onError }:
  { session: Session; a: PendingAction; rules: FilingRule[]; onDone: () => void; onError: (e: string) => void }) {
  const { t } = useLang()
  const p = parse(a.payload)
  const final = parse(a.finalPayload)
  const [editing, setEditing] = useState(false)
  const [note, setNote] = useState('')
  const [form, setForm] = useState({
    suggestedFolder: p.suggestedFolder ?? '', department: p.department ?? '', owner: p.owner ?? '',
    level: p.level ?? 1, tags: (p.tags ?? []).join(', '),
  })

  async function review(approve: boolean, override = false) {
    const payload = override ? {
      suggestedFolder: form.suggestedFolder, department: form.department || null, owner: form.owner,
      level: form.department ? Number(form.level) : null, tags: form.tags.split(/[,،]/).map(s => s.trim()).filter(Boolean),
    } : undefined
    try { await api.review(session, a.id, approve, note || undefined, payload); onDone() }
    catch (e) { onError(e instanceof Error ? e.message : String(e)) }
  }

  function pickRule(id: string) {
    const r = rules.find(x => x.id === id)
    if (r) setForm({ suggestedFolder: r.folder, department: r.department ?? '', owner: r.owner, level: r.level ?? 1, tags: r.tags.join(', ') })
  }

  const statusColor = a.status === 'pending' ? 'bg-sky-100 text-sky-800' : a.status === 'rejected' ? 'bg-red-100 text-red-700' : 'bg-emerald-100 text-emerald-800'
  return (
    <div className="space-y-2 rounded-lg border p-3 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <b dir="auto">#{a.id} · {p.title ?? a.type}</b>
        <span className="flex items-center gap-2 text-xs text-slate-500">
          {t.ap.by} {a.proposedBy}
          <span className={`rounded px-1.5 py-0.5 ${statusColor}`}>{t.ap.statuses[a.status] ?? a.status}</span>
        </span>
      </div>
      {a.type === 'file_document' ? (
        <div className="grid gap-1 sm:grid-cols-2">
          <div><span className="text-slate-500">{t.ap.folder}: </span><span dir="ltr" className="font-mono text-xs">{p.suggestedFolder}</span></div>
          <div><span className="text-slate-500">{t.ap.department}: </span>{p.department ? t.depts[p.department] ?? p.department : t.ap.stays}</div>
          <div><span className="text-slate-500">{t.ap.level}: </span><LevelBadge level={p.level} /></div>
          <div><span className="text-slate-500">{t.fl.confidence}: </span><Confidence value={p.confidence} /></div>
          <div className="sm:col-span-2"><GuideRule line={p.guideLine} guide={p.guide} /></div>
        </div>
      ) : <pre dir="auto" className="overflow-x-auto rounded bg-slate-50 p-2 text-xs">{a.payload}</pre>}

      {a.status !== 'pending' && a.reviewer && (
        <p className="text-xs text-slate-500">
          {t.ap.reviewedBy} {a.reviewer}{a.reviewNote ? ` · «${a.reviewNote}»` : ''}
          {a.status === 'overridden' && final.suggestedFolder && <> → <span dir="ltr" className="font-mono">{final.suggestedFolder}</span>, <LevelBadge level={final.level} /></>}
        </p>
      )}

      {a.canReview && (
        <div className="space-y-2 border-t pt-2">
          {editing && a.type === 'file_document' && (
            <div className="grid gap-2 sm:grid-cols-2">
              <select className="rounded border px-2 py-1 sm:col-span-2" defaultValue="" onChange={e => pickRule(e.target.value)}>
                <option value="" disabled>— {t.fl.alternatives} —</option>
                {rules.map(r => <option key={r.id} value={r.id}>{r.folder}</option>)}
              </select>
              <label className="grid gap-0.5"><span className="text-xs text-slate-500">{t.ap.folder}</span>
                <input dir="ltr" className="rounded border px-2 py-1 font-mono text-xs" value={form.suggestedFolder} onChange={e => setForm({ ...form, suggestedFolder: e.target.value })} /></label>
              <label className="grid gap-0.5"><span className="text-xs text-slate-500">{t.ap.department}</span>
                <select className="rounded border px-2 py-1" value={form.department} onChange={e => setForm({ ...form, department: e.target.value })}>
                  <option value="">{t.ap.stays}</option>
                  {DEPARTMENTS.map(d => <option key={d} value={d}>{t.depts[d]}</option>)}
                </select></label>
              <label className="grid gap-0.5"><span className="text-xs text-slate-500">{t.ap.owner}</span>
                <input dir="auto" className="rounded border px-2 py-1" value={form.owner} onChange={e => setForm({ ...form, owner: e.target.value })} /></label>
              <label className="grid gap-0.5"><span className="text-xs text-slate-500">{t.ap.level}</span>
                <select className="rounded border px-2 py-1" value={form.level} onChange={e => setForm({ ...form, level: Number(e.target.value) })}>
                  {t.levels.map((l, i) => <option key={i} value={i}>{l}</option>)}
                </select></label>
              <label className="grid gap-0.5 sm:col-span-2"><span className="text-xs text-slate-500">{t.ap.tags}</span>
                <input dir="auto" className="rounded border px-2 py-1" value={form.tags} onChange={e => setForm({ ...form, tags: e.target.value })} /></label>
            </div>
          )}
          <input dir="auto" className="w-full rounded border px-2 py-1" placeholder={t.ap.note} value={note} onChange={e => setNote(e.target.value)} />
          <div className="flex flex-wrap gap-2">
            {editing
              ? <button onClick={() => review(true, true)} className="rounded bg-emerald-600 px-3 py-1 text-white">{t.ap.override}</button>
              : <>
                  <button onClick={() => review(true)} className="rounded bg-emerald-600 px-3 py-1 text-white">{t.ap.approve}</button>
                  {a.type === 'file_document' && <button onClick={() => setEditing(true)} className="rounded border px-3 py-1">{t.ap.override}…</button>}
                </>}
            <button onClick={() => review(false)} className="rounded bg-red-600 px-3 py-1 text-white">{t.ap.reject}</button>
          </div>
        </div>
      )}
    </div>
  )
}
