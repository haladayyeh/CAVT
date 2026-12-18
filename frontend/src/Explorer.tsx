import { ChevronLeft, ChevronRight, Copy, FileSearch, Search, SlidersHorizontal, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, type DocPage, type DocQuery, type Facets, type Session } from './api'
import { useLang } from './i18n'
import { useReveal } from './motion'
import { EmptyState, ErrorText, LevelBadge, PageHeader, Skeleton, StatusBadge, Warn, fmtDate } from './ui'

// Document Explorer: search and filter what this user may see. Filtering, counting and paging all happen
// on the server after the access policy, so restricted documents never reach the browser.
export function Explorer({ session, onOpen }: { session: Session; onOpen: (id: string) => void }) {
  const { t } = useLang()
  const [facets, setFacets] = useState<Facets | null>(null)
  const [query, setQuery] = useState<DocQuery>({ sort: 'date', page: 1, pageSize: 20 })
  const [text, setText] = useState('')
  const [data, setData] = useState<DocPage | null>(null)
  const [error, setError] = useState('')
  const [showFilters, setShowFilters] = useState(false)
  const root = useRef<HTMLDivElement>(null)
  const results = useRef<HTMLDivElement>(null)
  useReveal(root, [])
  useReveal(results, [data])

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
    <label className="label">
      {label}
      <select value={(query[k] as string) ?? ''} onChange={e => set(k, e.target.value)} className={`field py-1.5 ${query[k] ? 'ring-brand-500/50 bg-brand-50/60' : ''}`}>
        <option value="">{t.ex.all}</option>
        {options.map(o => <option key={o.key} value={o.key}>{o.label} ({o.count})</option>)}
      </select>
    </label>
  )
  const typeLabel = (k?: string) => (k && t.pt.types[k]) ?? k ?? ''

  return (
    <div ref={root} className="flex min-h-0 flex-1 flex-col">
      <PageHeader eyebrow={t.ex.eyebrow} title={t.tabDocs} subtitle={t.ex.subtitle} />
      <div data-reveal className="glass-strong mb-4 rounded-[var(--radius-card)] p-4">
        <div className="relative">
          <Search className="pointer-events-none absolute start-3.5 top-1/2 h-4.5 w-4.5 -translate-y-1/2 text-stone-400" aria-hidden="true" />
          <input dir="auto" value={text} onChange={e => setText(e.target.value)} placeholder={t.ex.search} maxLength={200}
            className="field py-3 ps-11 pe-10 text-base" aria-label={t.ex.search} />
          {text && <button onClick={() => setText('')} className="absolute end-2 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-stone-400 hover:bg-brand-50 hover:text-brand-700" aria-label={t.ex.clear}><X className="h-4 w-4" /></button>}
        </div>
        <button onClick={() => setShowFilters(v => !v)} aria-expanded={showFilters} className="btn btn-quiet btn-sm mt-2 md:hidden">
          <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />{t.ex.filters}
        </button>
        {facets ? (
          <div className={`${showFilters ? 'grid' : 'hidden'} mt-3 grid-cols-2 gap-2 sm:grid-cols-4 md:grid lg:grid-cols-7`}>
            {select('source', t.ex.source, facets.sources.map(f => ({ ...f, label: t.ex.sources[f.key] ?? f.key })))}
            {select('department', t.ex.department, facets.departments.map(f => ({ ...f, label: t.depts[f.key] ?? f.key })))}
            {select('status', t.ex.status, facets.statuses.map(f => ({ ...f, label: t.status[f.key] ?? f.key })))}
            {select('level', t.ex.level, facets.levels.filter(f => f.key !== null).map(f => ({ key: String(f.key), count: f.count, label: t.levels[f.key!] })))}
            {select('docType', t.ex.type, facets.docTypes.map(f => ({ ...f, label: typeLabel(f.key) })))}
            {select('lang', t.ex.lang, facets.languages.map(f => ({ ...f, label: t.ex.langs[f.key] ?? f.key })))}
            <label className="label">
              {t.ex.sort}
              <select value={query.sort} onChange={e => set('sort', e.target.value)} className="field py-1.5">
                <option value="date">{t.ex.byDate}</option><option value="title">{t.ex.byTitle}</option><option value="status">{t.ex.byStatus}</option>
              </select>
            </label>
          </div>
        ) : <div className="mt-3 hidden grid-cols-2 gap-2 sm:grid-cols-4 md:grid lg:grid-cols-7">{Array.from({ length: 7 }, (_, i) => <Skeleton key={i} className="h-12" />)}</div>}
      </div>

      <div className="mb-2 flex items-center justify-between px-1 text-sm text-stone-500">
        <span className="flex items-center gap-2" aria-live="polite">
          <SlidersHorizontal className="h-4 w-4" aria-hidden="true" />
          <span className={loading ? 'animate-pulse' : ''}><b className="tabular-nums text-ink">{data?.total ?? '…'}</b> {t.ex.results}</span>
        </span>
        {filtered && <button onClick={() => { setText(''); setQuery({ sort: query.sort, page: 1, pageSize: 20 }) }} className="btn btn-quiet btn-sm"><X className="h-3.5 w-3.5" aria-hidden="true" />{t.ex.clear}</button>}
      </div>

      <ErrorText error={error} />
      <div ref={results} className={`glass min-h-0 flex-1 overflow-auto transition-opacity ${loading && data ? 'opacity-60' : ''}`}>
        {!data && !error && <div className="space-y-2 p-4">{Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="h-12" />)}</div>}
        {data && data.rows.length === 0 && <EmptyState icon={FileSearch} title={t.ex.none} action={filtered ? <button onClick={() => { setText(''); setQuery({ sort: query.sort, page: 1, pageSize: 20 }) }} className="btn btn-ghost btn-sm">{t.ex.clear}</button> : undefined} />}
        {data && data.rows.length > 0 && (
          <table className="w-full text-sm">
            <thead className="sticky top-0 z-10 bg-white/85 text-xs text-stone-500 backdrop-blur-md">
              <tr className="border-b">
                <th className="px-4 py-3 text-start font-medium">{t.ex.title}</th>
                <th className="hidden px-4 py-3 text-start font-medium md:table-cell">{t.ex.department}</th>
                <th className="px-4 py-3 text-start font-medium">{t.ex.status}</th>
                <th className="hidden px-4 py-3 text-start font-medium lg:table-cell">{t.ex.level}</th>
                <th className="hidden px-4 py-3 text-start font-medium sm:table-cell">{t.ex.date}</th>
              </tr>
            </thead>
            <tbody>
              {data.rows.map(r => (
                <tr key={r.id} data-reveal onClick={() => onOpen(r.id)} tabIndex={0} onKeyDown={e => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), onOpen(r.id))}
                  className="group cursor-pointer border-b border-brand-800/[0.05] transition-colors last:border-0 hover:bg-white/80 focus-visible:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-brand-500/40">
                  <td className="px-4 py-3">
                    <span dir="auto" className="font-medium text-ink group-hover:text-brand-700">{r.title}</span>
                    <span className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-stone-500">
                      <span className="chip bg-stone-100 text-stone-600">{t.ex.sources[r.source] ?? r.source}</span>
                      {r.docType && <span>{typeLabel(r.docType)}</span>}
                      {r.externalRef && r.source === 'diwan' && <span dir="ltr" className="font-mono">{r.externalRef}</span>}
                      {r.versionLabel && <span className="chip bg-white text-stone-600 ring-1 ring-brand-800/10">{r.hasVersions && <Copy className="h-3 w-3" aria-hidden="true" />}{r.versionLabel}</span>}
                      {r.ocrConfidence != null && r.ocrConfidence < 0.6 && <Warn>OCR</Warn>}
                      <span className="md:hidden">{r.department ? t.depts[r.department] ?? r.department : ''}</span>
                    </span>
                  </td>
                  <td className="hidden px-4 py-3 text-stone-600 md:table-cell">{r.department ? t.depts[r.department] ?? r.department : '—'}</td>
                  <td className="px-4 py-3"><StatusBadge status={r.status} /></td>
                  <td className="hidden px-4 py-3 lg:table-cell"><LevelBadge level={r.classificationLevel} /></td>
                  <td className="hidden whitespace-nowrap px-4 py-3 tabular-nums text-stone-500 sm:table-cell">{fmtDate(r.docDate)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      {data && pages > 1 && (
        <nav className="mt-4 flex items-center justify-center gap-3 text-sm" aria-label={t.ex.page}>
          <button disabled={query.page === 1} onClick={() => setQuery(q => ({ ...q, page: (q.page ?? 1) - 1 }))} className="btn btn-ghost btn-sm">
            <ChevronLeft className="h-4 w-4 rtl:rotate-180" aria-hidden="true" />{t.ex.prev}
          </button>
          <span className="tabular-nums text-stone-500">{t.ex.page} <b className="text-ink">{query.page}</b> {t.ex.of} {pages}</span>
          <button disabled={(query.page ?? 1) >= pages} onClick={() => setQuery(q => ({ ...q, page: (q.page ?? 1) + 1 }))} className="btn btn-ghost btn-sm">
            {t.ex.next}<ChevronRight className="h-4 w-4 rtl:rotate-180" aria-hidden="true" />
          </button>
        </nav>
      )}
    </div>
  )
}
