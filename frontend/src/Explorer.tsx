import { useEffect, useRef, useState } from 'react'
import { api, type DocPage, type DocQuery, type Facets, type Session } from './api'
import { useLang } from './i18n'
import { useReveal } from './motion'
import { Card, ErrorText, LevelBadge, StatusBadge, Warn, fmtDate } from './ui'

// Document Explorer: search and filter what this user may see. Filtering, counting and paging all happen
// on the server after the access policy, so restricted documents never reach the browser.
export function Explorer({ session, onOpen }: { session: Session; onOpen: (id: string) => void }) {
  const { t } = useLang()
  const [facets, setFacets] = useState<Facets | null>(null)
  const [query, setQuery] = useState<DocQuery>({ sort: 'date', page: 1, pageSize: 20 })
  const [text, setText] = useState('')
  const [data, setData] = useState<DocPage | null>(null)
  const [error, setError] = useState('')
  const root = useRef<HTMLDivElement>(null)
  useReveal(root, [data?.page, data?.total])

  useEffect(() => { api.facets(session).then(setFacets).catch(() => {}) }, [session])
  // Debounced search box.
  useEffect(() => {
    const h = setTimeout(() => setQuery(q => (q.q ?? '') === text.trim() ? q : { ...q, q: text.trim(), page: 1 }), 300)
    return () => clearTimeout(h)
  }, [text])
  // The rows shown belong to loadedKey; while it differs from the current query, a request is in flight.
  const key = JSON.stringify(query)
  const [loadedKey, setLoadedKey] = useState('')
  const loading = loadedKey !== key
  useEffect(() => {
    let live = true
    api.documents(session, JSON.parse(key) as DocQuery)
      .then(d => { if (live) { setData(d); setError('') } })
      .catch(e => { if (live) setError(String(e.message ?? e)) })
      .finally(() => { if (live) setLoadedKey(key) })
    return () => { live = false }
  }, [session, key])

  const set = (k: keyof DocQuery, v: string) => setQuery(q => ({ ...q, [k]: v, page: 1 }))
  const filtered = !!(query.q || query.source || query.department || query.status || query.level || query.docType || query.lang)
  const pages = data ? Math.max(1, Math.ceil(data.total / data.pageSize)) : 1

  const select = (k: keyof DocQuery, label: string, options: { key: string; count: number; label: string }[]) => (
    <label className="grid gap-0.5 text-xs text-slate-500">
      {label}
      <select value={(query[k] as string) ?? ''} onChange={e => set(k, e.target.value)}
        className="rounded-lg border bg-white px-2 py-1.5 text-sm text-slate-900">
        <option value="">{t.ex.all}</option>
        {options.map(o => <option key={o.key} value={o.key}>{o.label} ({o.count})</option>)}
      </select>
    </label>
  )

  return (
    <div ref={root} className="flex min-h-0 flex-1 flex-col gap-3">
      <Card className="space-y-3">
        <input dir="auto" value={text} onChange={e => setText(e.target.value)} placeholder={t.ex.search} maxLength={200}
          className="w-full rounded-lg border px-3 py-2" aria-label={t.ex.search} />
        {facets && (
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-7">
            {select('source', t.ex.source, facets.sources.map(f => ({ ...f, label: t.ex.sources[f.key] ?? f.key })))}
            {select('department', t.ex.department, facets.departments.map(f => ({ ...f, label: t.depts[f.key] ?? f.key })))}
            {select('status', t.ex.status, facets.statuses.map(f => ({ ...f, label: t.status[f.key] ?? f.key })))}
            {select('level', t.ex.level, facets.levels.filter(f => f.key !== null).map(f => ({ key: String(f.key), count: f.count, label: t.levels[f.key!] })))}
            {select('docType', t.ex.type, facets.docTypes.map(f => ({ ...f, label: f.key })))}
            {select('lang', t.ex.lang, facets.languages.map(f => ({ ...f, label: t.ex.langs[f.key] ?? f.key })))}
            <label className="grid gap-0.5 text-xs text-slate-500">
              {t.ex.sort}
              <select value={query.sort} onChange={e => set('sort', e.target.value)} className="rounded-lg border bg-white px-2 py-1.5 text-sm text-slate-900">
                <option value="date">{t.ex.byDate}</option><option value="title">{t.ex.byTitle}</option><option value="status">{t.ex.byStatus}</option>
              </select>
            </label>
          </div>
        )}
        <div className="flex items-center justify-between text-sm text-slate-500">
          <span className={loading ? 'animate-pulse' : ''}><b className="tabular-nums text-slate-900">{data?.total ?? '…'}</b> {t.ex.results}</span>
          {filtered && <button onClick={() => { setText(''); setQuery({ sort: query.sort, page: 1, pageSize: 20 }) }} className="hover:underline">{t.ex.clear}</button>}
        </div>
      </Card>

      <ErrorText error={error} />
      <Card className="min-h-0 flex-1 overflow-auto p-0">
        {data && data.rows.length === 0 && <p className="p-6 text-center text-sm text-slate-400">{t.ex.none}</p>}
        {data && data.rows.length > 0 && (
          <table className="w-full text-sm">
            <thead className="sticky top-0 z-10 bg-white text-xs text-slate-500 shadow-[0_1px_0_var(--color-slate-200)]">
              <tr>
                <th className="p-3 text-start font-medium">{t.ex.title}</th>
                <th className="hidden p-3 text-start font-medium md:table-cell">{t.ex.department}</th>
                <th className="p-3 text-start font-medium">{t.ex.status}</th>
                <th className="hidden p-3 text-start font-medium lg:table-cell">{t.ex.level}</th>
                <th className="hidden p-3 text-start font-medium sm:table-cell">{t.ex.date}</th>
              </tr>
            </thead>
            <tbody>
              {data.rows.map(r => (
                <tr key={r.id} data-reveal onClick={() => onOpen(r.id)} tabIndex={0} onKeyDown={e => e.key === 'Enter' && onOpen(r.id)}
                  className="cursor-pointer border-t hover:bg-sky-50/60 focus:bg-sky-50 focus:outline-none">
                  <td className="p-3">
                    <span dir="auto" className="font-medium">{r.title}</span>
                    <span className="mt-0.5 flex flex-wrap items-center gap-x-2 text-xs text-slate-500">
                      <span>{t.ex.sources[r.source] ?? r.source}</span>
                      {r.externalRef && r.source === 'diwan' && <span dir="ltr" className="font-mono">{r.externalRef}</span>}
                      {r.versionLabel && <span className="rounded bg-slate-100 px-1">{r.versionLabel}{r.hasVersions ? ' ⧉' : ''}</span>}
                      {r.ocrConfidence != null && r.ocrConfidence < 0.6 && <Warn>OCR</Warn>}
                    </span>
                  </td>
                  <td className="hidden p-3 text-slate-600 md:table-cell">{r.department ? t.depts[r.department] ?? r.department : '—'}</td>
                  <td className="p-3"><StatusBadge status={r.status} /></td>
                  <td className="hidden p-3 lg:table-cell"><LevelBadge level={r.classificationLevel} /></td>
                  <td className="hidden whitespace-nowrap p-3 tabular-nums text-slate-500 sm:table-cell">{fmtDate(r.docDate)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
      {data && pages > 1 && (
        <div className="flex items-center justify-center gap-3 text-sm">
          <button disabled={query.page === 1} onClick={() => setQuery(q => ({ ...q, page: (q.page ?? 1) - 1 }))}
            className="rounded-lg border bg-white px-3 py-1 disabled:opacity-40">{t.ex.prev}</button>
          <span className="tabular-nums text-slate-500">{t.ex.page} {query.page} {t.ex.of} {pages}</span>
          <button disabled={(query.page ?? 1) >= pages} onClick={() => setQuery(q => ({ ...q, page: (q.page ?? 1) + 1 }))}
            className="rounded-lg border bg-white px-3 py-1 disabled:opacity-40">{t.ex.next}</button>
        </div>
      )}
    </div>
  )
}
