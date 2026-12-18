import { useEffect, useState } from 'react'
import { api, type FilingPayload, type Session } from './api'
import { useLang } from './i18n'
import { Card, Confidence, ErrorText, GuideRule, LevelBadge } from './ui'

// Use case 03: "where should this be filed?" Upload -> guide-based suggestion -> pending approval.
export function Filing({ session }: { session: Session }) {
  const { t } = useLang()
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<{ actionId: number; suggestion: FilingPayload; title?: string } | null>(null)

  if (session.role === 'student') return <Card><p className="text-sm text-slate-500">{t.fl.noStudents}</p></Card>

  async function upload() {
    if (!file) return
    setBusy(true); setError(''); setResult(null)
    try { setResult(await api.upload(session, file, title || undefined)) }
    catch (e) { setError(e instanceof Error ? e.message : String(e)) }
    finally { setBusy(false) }
  }

  return (
    <div className="flex-1 space-y-4 overflow-y-auto">
      <Card className="space-y-3">
        <div>
          <h2 className="font-semibold">{t.fl.title}</h2>
          <p className="text-sm text-slate-500">{t.fl.hint}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="cursor-pointer rounded border border-dashed px-3 py-2 text-sm hover:bg-slate-50">
            {file ? file.name : t.fl.choose}
            <input type="file" accept=".docx,.pdf,.txt,.md" className="hidden" onChange={e => setFile(e.target.files?.[0] ?? null)} />
          </label>
          <input dir="auto" value={title} onChange={e => setTitle(e.target.value)} placeholder={t.fl.titleOpt}
            className="min-w-48 flex-1 rounded border px-3 py-2 text-sm" />
          <button onClick={upload} disabled={!file || busy} className="rounded bg-slate-900 px-4 py-2 text-sm text-white disabled:opacity-50">
            {busy ? t.fl.uploading : t.fl.upload}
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
  return (
    <Card className="space-y-2 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">{t.fl.suggestion}</h3>
        {actionId && <span className="rounded bg-sky-100 px-2 py-0.5 text-sky-800">{t.fl.sentForApproval}{actionId}</span>}
      </div>
      {s.needsOcr && <p className="text-amber-700">⚠ {t.fl.needsOcr}</p>}
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
        <dt className="text-slate-500">{t.ap.folder}</dt><dd dir="ltr" className="text-start font-mono text-xs">{s.suggestedFolder}</dd>
        <dt className="text-slate-500">{t.ap.department}</dt><dd>{s.department ? t.depts[s.department] ?? s.department : t.ap.stays}</dd>
        <dt className="text-slate-500">{t.ap.owner}</dt><dd dir="auto">{s.owner}</dd>
        <dt className="text-slate-500">{t.ap.level}</dt><dd><LevelBadge level={s.level} /></dd>
        <dt className="text-slate-500">{t.ap.tags}</dt><dd dir="auto">{s.tags?.join('، ')}</dd>
        <dt className="text-slate-500">{t.fl.confidence}</dt><dd><Confidence value={s.confidence} /></dd>
        {s.matchedKeywords && s.matchedKeywords.length > 0 && <><dt className="text-slate-500">{t.fl.matched}</dt><dd dir="auto">{s.matchedKeywords.join('، ')}</dd></>}
      </dl>
      <GuideRule line={s.guideLine} guide={s.guide} />
      {s.alternatives && s.alternatives.length > 0 && (
        <p className="text-xs text-slate-500">{t.fl.alternatives}: {s.alternatives.map(a => a.folder).join(' · ')}</p>
      )}
    </Card>
  )
}

function Unclassified({ session }: { session: Session }) {
  const { t } = useLang()
  const [docs, setDocs] = useState<Awaited<ReturnType<typeof api.unclassified>>>([])
  const [last, setLast] = useState<{ actionId: number; suggestion: FilingPayload } | null>(null)
  const [error, setError] = useState('')
  const load = () => api.unclassified(session).then(setDocs).catch(e => setError(String(e.message ?? e)))
  useEffect(() => { load() }, [session])  // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <Card className="space-y-2">
      <h3 className="font-semibold">{t.fl.unclassified}</h3>
      <ErrorText error={error} />
      <ul className="divide-y text-sm">
        {docs.map(d => (
          <li key={d.id} className="flex items-center justify-between gap-2 py-2">
            <span>
              <b dir="auto">{d.title}</b>
              <span className="block font-mono text-xs text-slate-400" dir="ltr">{d.folderPath}{d.uploadedBy ? ` · ${d.uploadedBy}` : ''}</span>
            </span>
            {d.hasPendingProposal
              ? <span className="text-xs text-slate-500">{t.fl.pending}</span>
              : <button onClick={() => api.suggest(session, d.id).then(r => { setLast(r); load() }).catch(e => setError(String(e.message ?? e)))}
                  className="rounded border px-2 py-1 text-xs hover:bg-slate-50">{t.fl.suggest}</button>}
          </li>
        ))}
      </ul>
      {last && <SuggestionCard s={last.suggestion} actionId={last.actionId} />}
    </Card>
  )
}
