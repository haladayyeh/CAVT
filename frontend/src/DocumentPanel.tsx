import { FileText, GitBranch, Info } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, type DocDetail, type Session } from './api'
import { useLang } from './i18n'
import { Drawer } from './overlay'
import { LevelBadge, Meta, Skeleton, StatusBadge, Warn, fmtDate } from './ui'

// Side panel for a document: details, version timeline (latest approved vs draft/superseded) and the indexed text.
// The API answers 404 for a document this user may not read, exactly as for one that does not exist.
export function DocumentPanel({ session, id, page, onClose, onOpen }:
  { session: Session; id: string; page?: number; onClose: () => void; onOpen: (id: string) => void }) {
  const { t } = useLang()
  const [data, setData] = useState<DocDetail | null>(null)
  const [error, setError] = useState('')

  // The parent remounts this panel (key = document id), so state starts empty for each document.
  useEffect(() => {
    api.document(session, id).then(setData).catch(() => setError(t.doc.notFound))
  }, [id, session, t.doc.notFound])

  const d = data?.document
  return (
    <Drawer label={d?.title ?? t.doc.metadata} closeLabel={t.doc.close} onClose={onClose} header={<>
      <p className="eyebrow mb-1 flex items-center gap-1.5"><FileText className="h-3.5 w-3.5" aria-hidden="true" />{d ? (t.ex.sources[d.source] ?? d.source) : '…'}</p>
      {d ? <h2 dir="auto" className="text-lg font-semibold leading-snug">{d.title}</h2> : !error && <Skeleton className="h-6 w-64" />}
    </>}>
          <div className="flex-1 space-y-6 overflow-y-auto p-5 text-sm">
            {error && <p role="alert" className="rounded-xl bg-brand-50 p-3 text-brand-700 ring-1 ring-brand-600/20">{error}</p>}
            {!d && !error && <div className="space-y-3"><Skeleton className="h-6 w-40" /><Skeleton className="h-28" /><Skeleton className="h-40" /></div>}
            {d && data && (
              <>
                <div data-reveal className="flex flex-wrap gap-1.5">
                  <StatusBadge status={d.status} />
                  <LevelBadge level={d.classificationLevel} />
                  {d.versionLabel && <span className="chip bg-white text-stone-600 ring-1 ring-brand-800/10">{d.versionLabel}</span>}
                  {d.ocrConfidence != null && d.ocrConfidence < 0.6 && <Warn>{t.doc.lowOcr}</Warn>}
                </div>

                <section data-reveal className="rounded-2xl bg-white/70 p-4 ring-1 ring-brand-800/[0.07]">
                  <h3 className="eyebrow mb-3 flex items-center gap-1.5"><Info className="h-3.5 w-3.5" aria-hidden="true" />{t.doc.metadata}</h3>
                  <dl className="grid grid-cols-[auto_1fr] gap-x-5 gap-y-2">
                    {d.department && <Meta label={t.doc.department}>{t.depts[d.department] ?? d.department}</Meta>}
                    {d.docDate && <Meta label={t.doc.date}><span className="tabular-nums">{fmtDate(d.docDate)}</span></Meta>}
                    {d.externalRef && <Meta label={t.doc.ref} mono>{d.externalRef}</Meta>}
                    {d.correspondent && <Meta label={t.doc.correspondent}>{d.correspondent}</Meta>}
                    {d.owner && <Meta label={t.doc.owner}>{d.owner}</Meta>}
                    {d.folderPath && <Meta label={t.doc.folder} mono>{d.folderPath}</Meta>}
                    {d.ocrConfidence != null && <Meta label={t.doc.ocr}>{Math.round(d.ocrConfidence * 100)}%</Meta>}
                  </dl>
                </section>

                {data.versions.length > 1 && (
                  <section data-reveal>
                    <h3 className="eyebrow mb-3 flex items-center gap-1.5"><GitBranch className="h-3.5 w-3.5" aria-hidden="true" />{t.doc.versions}</h3>
                    <ol className="relative space-y-3 ps-6 before:absolute before:inset-y-2 before:start-[7px] before:w-px before:bg-brand-800/10">
                      {data.versions.map(v => (
                        <li key={v.id} className={`relative ${v.status === 'superseded' ? 'opacity-60' : ''}`}>
                          <span className={`absolute -start-6 top-1 h-[15px] w-[15px] rounded-full ring-4 ring-white ${v.status === 'approved' ? 'bg-emerald-600' : v.status === 'draft' ? 'bg-amber-500' : 'bg-stone-300'}`} />
                          <button disabled={v.current} onClick={() => onOpen(v.id)}
                            className={`w-full rounded-xl p-2.5 text-start transition ${v.current ? 'bg-brand-50 ring-1 ring-brand-600/20' : 'hover:bg-white/80'}`}>
                            <span className="me-2 font-mono text-xs text-stone-500">{v.versionLabel}</span>
                            <span dir="auto" className="font-medium">{v.title}</span>
                            <span className="mt-1 flex flex-wrap items-center gap-2 text-xs text-stone-500">
                              <StatusBadge status={v.status} /> <span className="tabular-nums">{fmtDate(v.docDate)}</span>
                              {v.current && <b className="text-brand-700">{t.doc.current}</b>}
                            </span>
                          </button>
                        </li>
                      ))}
                    </ol>
                  </section>
                )}

                <section data-reveal>
                  <h3 className="eyebrow mb-3 flex items-center gap-1.5"><FileText className="h-3.5 w-3.5" aria-hidden="true" />{t.doc.text}</h3>
                  {data.chunks.length === 0 && <p className="text-stone-400">{t.doc.noText}</p>}
                  <div className="space-y-2">
                    {data.chunks.map(c => (
                      <p key={c.id} dir="auto"
                        className={`whitespace-pre-wrap rounded-xl p-3 leading-relaxed ${page && c.page === page ? 'bg-amber-50 ring-1 ring-amber-400/60' : 'bg-white/60 ring-1 ring-brand-800/[0.05]'}`}>
                        {c.page && <span className="me-2 rounded-md bg-stone-100 px-1.5 py-0.5 text-[0.7rem] text-stone-500">{t.page} {c.page}</span>}
                        {c.text}
                      </p>
                    ))}
                  </div>
                </section>
              </>
            )}
          </div>
    </Drawer>
  )
}
