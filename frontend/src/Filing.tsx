import { CloudUpload, FileUp, FolderTree, Lightbulb, ShieldCheck, UserCheck, type LucideIcon } from 'lucide-react'
import { useEffect, useRef, useState, type DragEvent, type ReactNode } from 'react'
import { api, type FilingPayload, type Session } from './api'
import { useLang } from './i18n'
import { useGrowBars, useReveal } from './motion'
import { useToast } from './overlay'
import { Card, Confidence, EmptyState, ErrorText, GuideRule, LevelBadge, PageHeader, SectionTitle } from './ui'

const ACCEPT = '.docx,.pdf,.txt,.md'

// Use case 03: "where should this be filed?" Upload -> guide-based suggestion -> pending approval.
// The suggestion is a recommendation only: nothing moves until the responsible reviewer approves it.
export function Filing({ session }: { session: Session }) {
  const { t } = useLang()
  const toast = useToast()
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const [busy, setBusy] = useState(false)
  const [drag, setDrag] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<{ actionId: number; suggestion: FilingPayload; title?: string } | null>(null)
  const root = useRef<HTMLDivElement>(null)
  useReveal(root, [])

  if (session.role === 'student')
    return <div ref={root}><PageHeader eyebrow={t.fl.eyebrow} title={t.fl.title} /><div className="glass"><EmptyState icon={ShieldCheck} title={t.fl.noStudents} /></div></div>

  async function upload() {
    if (!file) return
    setBusy(true); setError(''); setResult(null)
    try {
      const r = await api.upload(session, file, title || undefined)
      setResult(r)
      toast(`${t.fl.sentForApproval}${r.actionId}`)
    } catch (e) { setError((e as { status?: number }).status === 429 ? t.rateLimited : e instanceof Error ? e.message : String(e)) }
    finally { setBusy(false) }
  }
  const onDrop = (e: DragEvent) => { e.preventDefault(); setDrag(false); const f = e.dataTransfer.files?.[0]; if (f) setFile(f) }
  const step = result ? 3 : file ? 2 : 1

  return (
    <div ref={root} className="space-y-4 pb-6">
      <PageHeader eyebrow={t.fl.eyebrow} title={t.fl.title} subtitle={t.fl.hint} />
      <ol data-reveal className="grid gap-2 sm:grid-cols-3">
        {([[t.fl.step1, FileUp], [t.fl.step2, Lightbulb], [t.fl.step3, UserCheck]] as [string, LucideIcon][]).map(([label, Icon], i) => (
          <li key={label} className={`flex items-center gap-3 rounded-2xl px-4 py-3 text-sm ring-1 transition ${step > i ? 'bg-white/80 ring-brand-600/20' : 'bg-white/40 ring-brand-800/[0.06] text-stone-500'}`}>
            <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-full text-xs font-semibold ${step > i + 1 ? 'bg-emerald-600 text-white' : step === i + 1 ? 'bg-brand-600 text-white' : 'bg-stone-100'}`}><Icon className="h-4 w-4" aria-hidden="true" /></span>
            <span><span className="block text-xs text-stone-400">{i + 1}</span>{label}</span>
          </li>
        ))}
      </ol>

      <Card className="space-y-4">
        <label data-reveal onDragOver={e => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)} onDrop={onDrop}
          className={`flex cursor-pointer flex-col items-center gap-2 rounded-2xl border-2 border-dashed px-6 py-10 text-center transition ${drag ? 'border-brand-500 bg-brand-50/70' : 'border-brand-800/15 bg-white/50 hover:border-brand-400 hover:bg-white/80'}`}>
          <span className="grid h-12 w-12 place-items-center rounded-2xl bg-brand-100 text-brand-700"><CloudUpload className="h-6 w-6" aria-hidden="true" /></span>
          <span className="font-medium">{file ? file.name : t.fl.choose}</span>
          <span className="text-xs text-stone-500">{file ? `${Math.max(1, Math.round(file.size / 1024))} KB` : t.fl.dropHint}</span>
          <input type="file" accept={ACCEPT} className="sr-only" onChange={e => setFile(e.target.files?.[0] ?? null)} />
        </label>
        <div data-reveal className="flex flex-wrap items-end gap-3">
          <label className="label min-w-48 flex-1">{t.fl.titleOpt}
            <input dir="auto" value={title} onChange={e => setTitle(e.target.value)} className="field" maxLength={300} />
          </label>
          <button onClick={upload} disabled={!file || busy} className="btn btn-primary py-2.5">
            <Lightbulb className={`h-4 w-4 ${busy ? 'animate-pulse' : ''}`} aria-hidden="true" />{busy ? t.fl.uploading : t.fl.upload}
          </button>
        </div>
        <ErrorText error={error} />
      </Card>
      {result && <SuggestionCard s={result.suggestion} actionId={result.actionId} />}
      {session.role === 'admin' && <Unclassified session={session} />}
    </div>
  )
}

export function SuggestionCard({ s, actionId }: { s: FilingPayload; actionId?: number }) {
  const { t } = useLang()
  const root = useRef<HTMLDivElement>(null)
  useReveal(root, [actionId])
  useGrowBars(root, [actionId])
  return (
    <div ref={root}>
      <Card tone="tint" className="space-y-4 text-sm">
        <div data-reveal className="flex flex-wrap items-center justify-between gap-2">
          <SectionTitle icon={Lightbulb}>{t.fl.suggestion}</SectionTitle>
          {actionId && <span className="chip bg-sky-50 text-sky-800 ring-1 ring-inset ring-sky-600/20"><UserCheck className="h-3 w-3" aria-hidden="true" />{t.fl.sentForApproval}{actionId}</span>}
        </div>
        <p data-reveal className="rounded-xl bg-white/70 px-3 py-2 text-xs text-stone-600 ring-1 ring-brand-800/[0.06]">{t.fl.recommendation}</p>
        {s.needsOcr && <p data-reveal className="text-amber-800">⚠ {t.fl.needsOcr}</p>}
        <dl data-reveal className="grid gap-3 sm:grid-cols-2">
          <Field label={t.ap.folder} wide><span dir="ltr" className="flex items-center gap-2 font-mono text-xs"><FolderTree className="h-4 w-4 shrink-0 text-brand-600" aria-hidden="true" />{s.suggestedFolder}</span></Field>
          <Field label={t.ap.department}>{s.department ? t.depts[s.department] ?? s.department : t.ap.stays}</Field>
          <Field label={t.ap.owner}><bdi>{s.owner}</bdi></Field>
          <Field label={t.ap.level}><LevelBadge level={s.level} /></Field>
          <Field label={t.fl.confidence}><Confidence value={s.confidence} /></Field>
          <Field label={t.ap.tags} wide>
            <span className="flex flex-wrap gap-1.5">{s.tags?.map(tag => <span key={tag} className="chip bg-white text-stone-700 ring-1 ring-brand-800/10" dir="auto">#{tag}</span>)}</span>
          </Field>
          {s.matchedKeywords && s.matchedKeywords.length > 0 && <Field label={t.fl.matched} wide><bdi>{s.matchedKeywords.join('، ')}</bdi></Field>}
        </dl>
        <div data-reveal><GuideRule line={s.guideLine} guide={s.guide} /></div>
        {s.alternatives && s.alternatives.length > 0 && (
          <p data-reveal className="text-xs text-stone-500">{t.fl.alternatives}: <span dir="ltr" className="font-mono">{s.alternatives.map(a => a.folder).join(' · ')}</span></p>
        )}
      </Card>
    </div>
  )
}

function Field({ label, children, wide }: { label: string; children: ReactNode; wide?: boolean }) {
  return (
    <div className={`rounded-xl bg-white/70 p-3 ring-1 ring-brand-800/[0.06] ${wide ? 'sm:col-span-2' : ''}`}>
      <dt className="mb-1 text-xs text-stone-500">{label}</dt>
      <dd>{children}</dd>
    </div>
  )
}

function Unclassified({ session }: { session: Session }) {
  const { t } = useLang()
  const toast = useToast()
  const [docs, setDocs] = useState<Awaited<ReturnType<typeof api.unclassified>>>([])
  const [last, setLast] = useState<{ actionId: number; suggestion: FilingPayload } | null>(null)
  const [error, setError] = useState('')
  const load = () => api.unclassified(session).then(setDocs).catch(e => setError(String(e.message ?? e)))
  useEffect(() => { load() }, [session])  // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <Card className="space-y-3">
      <SectionTitle icon={ShieldCheck}>{t.fl.unclassified}</SectionTitle>
      <ErrorText error={error} />
      {docs.length === 0 && <p className="text-sm text-stone-400">{t.ap.empty}</p>}
      <ul className="divide-y divide-brand-800/[0.06] text-sm">
        {docs.map(d => (
          <li key={d.id} className="flex items-center justify-between gap-3 py-3">
            <span className="min-w-0">
              <b dir="auto" className="font-medium">{d.title}</b>
              <span className="block truncate font-mono text-xs text-stone-400" dir="ltr">{d.folderPath}{d.uploadedBy ? ` · ${d.uploadedBy}` : ''}</span>
            </span>
            {d.hasPendingProposal
              ? <span className="chip bg-sky-50 text-sky-800 ring-1 ring-inset ring-sky-600/20">{t.fl.pending}</span>
              : <button onClick={() => api.suggest(session, d.id).then(r => { setLast(r); load(); toast(`${t.fl.sentForApproval}${r.actionId}`) }).catch(e => setError(String(e.message ?? e)))}
                  className="btn btn-ghost btn-sm"><Lightbulb className="h-3.5 w-3.5" aria-hidden="true" />{t.fl.suggest}</button>}
          </li>
        ))}
      </ul>
      {last && <SuggestionCard s={last.suggestion} actionId={last.actionId} />}
    </Card>
  )
}
