import { useEffect, useState } from 'react'
import { api, type Followup, type Session } from './api'
import { useLang } from './i18n'
import { Card, ErrorText, Warn, fmtDate } from './ui'

// Use case 04: which correspondence needs follow-up. Only letters this user may see.
export function Followups({ session, onOpen }: { session: Session; onOpen: (id: string) => void }) {
  const { t } = useLang()
  const [items, setItems] = useState<Followup[] | null>(null)
  const [error, setError] = useState('')
  useEffect(() => { api.followups(session).then(setItems).catch(e => setError(String(e.message ?? e))) }, [session])

  return (
    <Card className="flex-1 space-y-3 overflow-y-auto">
      <div>
        <h2 className="font-semibold">{t.fu.title}</h2>
        <p className="text-sm text-slate-500">{t.fu.hint}</p>
      </div>
      <ErrorText error={error} />
      {items?.length === 0 && <p className="text-sm text-slate-400">{t.fu.none}</p>}
      <ul className="divide-y">
        {items?.map(f => (
          <li key={f.document.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
            <button onClick={() => onOpen(f.document.id)} className="text-start hover:underline">
              <b dir="auto">{f.document.title}</b>
              <span className="block text-xs text-slate-500" dir="auto">
                {f.document.externalRef} · {f.document.correspondent} · {fmtDate(f.document.docDate)}
              </span>
            </button>
            <div className="flex flex-wrap items-center gap-2 text-sm">
              {f.certainty === 'confirmed_pending'
                ? <span className="rounded bg-sky-100 px-2 py-0.5 text-sky-800">{t.fu.confirmed}</span>
                : <span className="rounded bg-orange-100 px-2 py-0.5 text-orange-800">{t.fu.uncertain}</span>}
              {f.lowOcr && <Warn>{t.flags.low_ocr_confidence}</Warn>}
              {f.overdue && <span className="rounded bg-red-100 px-2 py-0.5 text-red-700">{t.fu.overdue}</span>}
              {f.document.dueDate && !f.overdue && (
                <span className="text-slate-500">{t.fu.due} {fmtDate(f.document.dueDate)} ({f.daysLeft} {t.fu.daysLeft})</span>
              )}
            </div>
          </li>
        ))}
      </ul>
    </Card>
  )
}
