import { Check, ClipboardCheck, FolderTree, PenLine, ShieldCheck, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, type FilingPayload, type FilingRule, type PendingAction, type Session } from './api'
import { DEPARTMENTS, useLang } from './i18n'
import { useGrowBars, useReveal } from './motion'
import { ConfirmDialog, useToast, type ConfirmSpec } from './overlay'
import { Confidence, EmptyState, ErrorText, GuideRule, LevelBadge, PageHeader, Skeleton } from './ui'

const parse = (s?: string): FilingPayload => { try { return s ? JSON.parse(s) : {} } catch { return {} } }

// Human approval for every simulated write. The reviewer can approve, override any field, or reject,
// and confirms each decision in a dialog first. An approval changes only the index, never the source file.
export function Approvals({ session }: { session: Session }) {
  const { t } = useLang()
  const [items, setItems] = useState<PendingAction[] | null>(null)
  const [rules, setRules] = useState<FilingRule[]>([])
  const [showDone, setShowDone] = useState(false)
  const [error, setError] = useState('')
  const [confirm, setConfirm] = useState<ConfirmSpec | null>(null)
  const root = useRef<HTMLDivElement>(null)
  const list = useRef<HTMLDivElement>(null)
  const load = () => api.actions(session, showDone ? 'all' : 'pending').then(setItems).catch(e => setError(String(e.message ?? e)))
  useEffect(() => { load() }, [showDone, session])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { api.rules(session).then(setRules).catch(() => {}) }, [session])
  useReveal(root, [])
  useReveal(list, [items])
  useGrowBars(list, [items])

  const anyReviewable = items?.some(a => a.canReview)
  const pending = items?.filter(a => a.status === 'pending').length ?? 0
  return (
    <div ref={root} className="pb-6">
      <PageHeader eyebrow={t.ap.eyebrow} title={t.tabApprovals} subtitle={t.ap.subtitle}
        actions={
          <div role="tablist" className="glass flex gap-1 rounded-2xl p-1">
            {([[false, t.ap.statuses.pending], [true, t.ap.showDone]] as const).map(([v, label]) => (
              <button key={String(v)} role="tab" aria-selected={showDone === v} onClick={() => setShowDone(v)}
                className={`flex items-center gap-2 rounded-xl px-3 py-1.5 text-sm transition ${showDone === v ? 'bg-ink text-white' : 'text-stone-600 hover:bg-white/80'}`}>
                {label}{!v && !showDone && <span className="rounded-full bg-white/20 px-1.5 text-xs tabular-nums">{pending}</span>}
              </button>
            ))}
          </div>
        } />
      {items && !anyReviewable && session.role !== 'admin' && (
        <p data-reveal className="mb-4 flex items-start gap-2 rounded-2xl bg-white/60 px-4 py-3 text-sm text-stone-600 ring-1 ring-brand-800/[0.07]">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" aria-hidden="true" />{t.ap.notReviewer}
        </p>
      )}
      <ErrorText error={error} />
      {items === null && !error && <div className="space-y-3">{[0, 1].map(i => <Skeleton key={i} className="h-48" />)}</div>}
      {items?.length === 0 && <div className="glass"><EmptyState icon={ClipboardCheck} title={t.ap.empty} hint={t.ap.emptyHint} /></div>}
      <div ref={list} className="space-y-4">
        {items?.map(a => <ActionCard key={a.id} session={session} a={a} rules={rules} onDone={load} onError={setError} ask={setConfirm} />)}
      </div>
      {confirm && <ConfirmDialog spec={confirm} onClose={() => setConfirm(null)} />}
    </div>
  )
}

function ActionCard({ session, a, rules, onDone, onError, ask }: {
  session: Session; a: PendingAction; rules: FilingRule[]; onDone: () => void; onError: (e: string) => void; ask: (c: ConfirmSpec) => void
}) {
  const { t } = useLang()
  const toast = useToast()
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
    try {
      await api.review(session, a.id, approve, note || undefined, payload)
      toast(approve ? (override ? t.ap.doneOverride : t.ap.doneApprove) : t.ap.doneReject, approve ? 'success' : 'info')
      onDone()
    } catch (e) { onError(e instanceof Error ? e.message : String(e)) }
  }
  const target = (override: boolean) => (
    <span className="mt-2 block rounded-xl bg-white/70 p-3 text-xs ring-1 ring-brand-800/[0.07]">
      <span dir="ltr" className="block font-mono">{override ? form.suggestedFolder : p.suggestedFolder}</span>
      <span className="mt-1 block">{(override ? form.department : p.department) ? t.depts[(override ? form.department : p.department)!] : t.ap.stays}</span>
    </span>
  )
  const confirmApprove = (override: boolean) => ask({
    title: override ? t.ap.confirmOverride : t.ap.confirmApprove, tone: 'success', confirm: override ? t.ap.override : t.ap.approve,
    body: <>{t.ap.confirmBody}{target(override)}</>, onConfirm: () => review(true, override),
  })
  const confirmReject = () => ask({ title: t.ap.confirmReject, tone: 'danger', confirm: t.ap.reject, body: t.ap.confirmRejectBody, onConfirm: () => review(false) })

  function pickRule(id: string) {
    const r = rules.find(x => x.id === id)
    if (r) setForm({ suggestedFolder: r.folder, department: r.department ?? '', owner: r.owner, level: r.level ?? 1, tags: r.tags.join(', ') })
  }

  const statusColor = a.status === 'pending' ? 'bg-sky-50 text-sky-800 ring-sky-600/20' : a.status === 'rejected' ? 'bg-brand-50 text-brand-700 ring-brand-600/20' : 'bg-emerald-50 text-emerald-800 ring-emerald-600/20'
  return (
    <article data-reveal className="glass overflow-hidden">
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-brand-800/[0.06] px-5 py-4">
        <div className="min-w-0">
          <p className="text-xs text-stone-500"><span className="font-mono">#{a.id}</span> · {t.ap.by} <b className="font-medium text-ink">{a.proposedBy}</b> · <span className="tabular-nums">{new Date(a.createdAt).toLocaleString('en-GB')}</span></p>
          <h3 dir="auto" className="mt-0.5 font-semibold">{p.title ?? a.type}</h3>
        </div>
        <span className={`chip ring-1 ring-inset ${statusColor}`}>{a.status === 'pending' && <span className="pulse-dot h-1.5 w-1.5 rounded-full bg-sky-600 text-sky-600/50" />}{t.ap.statuses[a.status] ?? a.status}</span>
      </header>

      <div className="grid gap-4 p-5 text-sm lg:grid-cols-2">
        {a.type === 'file_document' ? (
          <>
            <section className="space-y-3">
              <p className="eyebrow">{t.ap.recommendation}</p>
              <p className="flex items-start gap-2"><FolderTree className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" aria-hidden="true" /><span dir="ltr" className="break-all font-mono text-xs">{p.suggestedFolder}</span></p>
              <dl className="grid grid-cols-[auto_1fr] items-center gap-x-4 gap-y-2">
                <dt className="text-stone-500">{t.ap.department}</dt><dd>{p.department ? t.depts[p.department] ?? p.department : t.ap.stays}</dd>
                <dt className="text-stone-500">{t.ap.owner}</dt><dd><bdi>{p.owner}</bdi></dd>
                <dt className="text-stone-500">{t.ap.level}</dt><dd><LevelBadge level={p.level} /></dd>
                <dt className="text-stone-500">{t.fl.confidence}</dt><dd><Confidence value={p.confidence} /></dd>
              </dl>
            </section>
            <section className="space-y-2">
              <p className="eyebrow">{t.ap.evidence}</p>
              <GuideRule line={p.guideLine} guide={p.guide} />
              {p.matchedKeywords && p.matchedKeywords.length > 0 && <p className="text-xs text-stone-500">{t.fl.matched}: <bdi>{p.matchedKeywords.join('، ')}</bdi></p>}
            </section>
          </>
        ) : <pre dir="auto" className="overflow-x-auto rounded-xl bg-white/70 p-3 text-xs lg:col-span-2">{a.payload}</pre>}
      </div>

      {a.status !== 'pending' && a.reviewer && (
        <p className="border-t border-brand-800/[0.06] px-5 py-3 text-xs text-stone-500">
          {t.ap.reviewedBy} <b className="text-ink">{a.reviewer}</b>{a.reviewNote ? ` · «${a.reviewNote}»` : ''}
          {a.status === 'overridden' && final.suggestedFolder && <> → <span dir="ltr" className="font-mono">{final.suggestedFolder}</span> <LevelBadge level={final.level} /></>}
        </p>
      )}

      {a.canReview && (
        <div className="space-y-3 border-t border-brand-800/[0.06] bg-white/30 px-5 py-4 text-sm">
          {editing && a.type === 'file_document' && (
            <div className="grid gap-3 rounded-2xl bg-white/70 p-4 ring-1 ring-brand-800/[0.07] sm:grid-cols-2">
              <label className="label sm:col-span-2">{t.fl.alternatives}
                <select className="field" defaultValue="" onChange={e => pickRule(e.target.value)}>
                  <option value="" disabled>—</option>
                  {rules.map(r => <option key={r.id} value={r.id}>{r.folder}</option>)}
                </select>
              </label>
              <label className="label">{t.ap.folder}
                <input dir="ltr" className="field font-mono text-xs" value={form.suggestedFolder} onChange={e => setForm({ ...form, suggestedFolder: e.target.value })} /></label>
              <label className="label">{t.ap.department}
                <select className="field" value={form.department} onChange={e => setForm({ ...form, department: e.target.value })}>
                  <option value="">{t.ap.stays}</option>
                  {DEPARTMENTS.map(d => <option key={d} value={d}>{t.depts[d]}</option>)}
                </select></label>
              <label className="label">{t.ap.owner}
                <input dir="auto" className="field" value={form.owner} onChange={e => setForm({ ...form, owner: e.target.value })} /></label>
              <label className="label">{t.ap.level}
                <select className="field" value={form.level} onChange={e => setForm({ ...form, level: Number(e.target.value) })}>
                  {t.levels.map((l, i) => <option key={i} value={i}>{l}</option>)}
                </select></label>
              <label className="label sm:col-span-2">{t.ap.tags}
                <input dir="auto" className="field" value={form.tags} onChange={e => setForm({ ...form, tags: e.target.value })} /></label>
            </div>
          )}
          <input dir="auto" className="field" placeholder={t.ap.note} aria-label={t.ap.note} value={note} onChange={e => setNote(e.target.value)} />
          <div className="flex flex-wrap gap-2">
            {editing
              ? <>
                  <button onClick={() => confirmApprove(true)} className="btn btn-success"><Check className="h-4 w-4" aria-hidden="true" />{t.ap.override}</button>
                  <button onClick={() => setEditing(false)} className="btn btn-ghost">{t.cancel}</button>
                </>
              : <>
                  <button onClick={() => confirmApprove(false)} className="btn btn-success"><Check className="h-4 w-4" aria-hidden="true" />{t.ap.approve}</button>
                  {a.type === 'file_document' && <button onClick={() => setEditing(true)} className="btn btn-ghost"><PenLine className="h-4 w-4" aria-hidden="true" />{t.ap.override}…</button>}
                </>}
            <button onClick={confirmReject} className="btn btn-danger ms-auto"><X className="h-4 w-4" aria-hidden="true" />{t.ap.reject}</button>
          </div>
        </div>
      )}
    </article>
  )
}
