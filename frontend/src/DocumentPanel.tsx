import { useEffect, useState } from 'react'
import { api, type DocDetail, type Session } from './api'
import { useLang } from './i18n'
import { LevelBadge, StatusBadge, Warn, fmtDate } from './ui'

// Side panel for a cited document: details, version timeline (latest approved vs draft/superseded) and the indexed text.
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
    <aside className="fixed inset-y-0 end-0 z-20 flex w-full max-w-md flex-col border-s bg-white shadow-2xl">
      <div className="flex items-start justify-between gap-2 border-b p-4">
        <h2 dir="auto" className="font-semibold">{d?.title ?? '…'}</h2>
        <button onClick={onClose} className="rounded px-2 py-1 text-sm hover:bg-slate-100">{t.doc.close} ✕</button>
      </div>
      <div className="flex-1 space-y-5 overflow-y-auto p-4 text-sm">
        {error && <p className="text-red-600">{error}</p>}
        {d && (
          <>
            <div className="flex flex-wrap gap-2">
              <StatusBadge status={d.status} />
              <LevelBadge level={d.classificationLevel} />
              {d.versionLabel && <span className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">{d.versionLabel}</span>}
              {d.ocrConfidence != null && d.ocrConfidence < 0.6 && <Warn>{t.doc.lowOcr}</Warn>}
            </div>
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
              {d.department && <><dt className="text-slate-500">{t.doc.department}</dt><dd>{t.depts[d.department] ?? d.department}</dd></>}
              {d.folderPath && <><dt className="text-slate-500">{t.doc.folder}</dt><dd dir="ltr" className="break-all text-start font-mono text-xs">{d.folderPath}</dd></>}
              {d.docDate && <><dt className="text-slate-500">{t.doc.date}</dt><dd>{fmtDate(d.docDate)}</dd></>}
              {d.externalRef && <><dt className="text-slate-500">{t.doc.ref}</dt><dd dir="ltr" className="break-all text-start font-mono text-xs">{d.externalRef}</dd></>}
              {d.owner && <><dt className="text-slate-500">{t.doc.owner}</dt><dd dir="auto">{d.owner}</dd></>}
              {d.correspondent && <><dt className="text-slate-500">{t.doc.correspondent}</dt><dd dir="auto">{d.correspondent}</dd></>}
              {d.ocrConfidence != null && <><dt className="text-slate-500">{t.doc.ocr}</dt><dd>{Math.round(d.ocrConfidence * 100)}%</dd></>}
            </dl>

            {data.versions.length > 1 && (
              <section>
                <h3 className="mb-2 font-medium">{t.doc.versions}</h3>
                <ol className="relative space-y-3 border-s-2 border-slate-200 ps-4">
                  {data.versions.map(v => (
                    <li key={v.id} className={v.status === 'superseded' ? 'opacity-50' : ''}>
                      <span className={`absolute -start-[7px] mt-1.5 h-3 w-3 rounded-full ${v.status === 'approved' ? 'bg-emerald-500' : v.status === 'draft' ? 'bg-amber-400' : 'bg-slate-300'}`} />
                      <button disabled={v.current} onClick={() => onOpen(v.id)} className="text-start hover:underline disabled:no-underline">
                        <span className="me-2 font-mono text-xs">{v.versionLabel}</span>
                        <span dir="auto">{v.title}</span>
                      </button>
                      <div className="mt-0.5 flex gap-2 text-xs text-slate-500">
                        <StatusBadge status={v.status} /> {fmtDate(v.docDate)} {v.current && <b>← {t.doc.current}</b>}
                      </div>
                    </li>
                  ))}
                </ol>
              </section>
            )}

            <section>
              <h3 className="mb-2 font-medium">{t.doc.text}</h3>
              {data.chunks.length === 0 && <p className="text-slate-400">{t.doc.noText}</p>}
              <div className="space-y-2">
                {data.chunks.map(c => (
                  <p key={c.id} dir="auto"
                    className={`whitespace-pre-wrap rounded p-2 leading-relaxed ${page && c.page === page ? 'bg-yellow-50 ring-1 ring-yellow-300' : 'bg-slate-50'}`}>
                    {c.page && <span className="me-2 text-xs text-slate-400">{t.page} {c.page}</span>}
                    {c.text}
                  </p>
                ))}
              </div>
            </section>
          </>
        )}
      </div>
    </aside>
  )
}
