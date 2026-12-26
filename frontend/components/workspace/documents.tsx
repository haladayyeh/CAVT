'use client'

import { Search } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Reveal } from '@/components/cavt/reveal'
import { api, type Citation, type Doc, type Session } from '@/lib/cavt-api'
import { cn } from '@/lib/utils'
import { Button, Drawer, Facts, Heading, inputClass, LevelChip, Note, PageTitle, Path, StatusChip, useLoad, useTexts } from './ui'

export function DocRow({ doc, onOpen }: { doc: Doc; onOpen: (id: string) => void }) {
  const { w } = useTexts()
  return (
    <button type="button" onClick={() => onOpen(doc.id)} className="group flex w-full flex-col gap-2 border-b border-border py-4 text-start transition-colors focus-visible:outline-2 focus-visible:outline-primary sm:flex-row sm:items-center sm:gap-4">
      <span className="min-w-0 flex-1">
        <span className="block font-semibold text-foreground transition-colors group-hover:text-primary"><bdi>{doc.title}</bdi></span>
        <span className="mt-0.5 block text-sm text-muted-foreground">
          {[w.sources[doc.source] ?? doc.source, doc.department && (w.depts[doc.department] ?? doc.department), doc.versionLabel, doc.docDate].filter(Boolean).join(' · ')}
        </span>
      </span>
      <span className="flex gap-1.5"><StatusChip status={doc.status} /><LevelChip level={doc.classificationLevel} /></span>
    </button>
  )
}

export function Documents({ session, onOpen }: { session: Session; onOpen: (id: string) => void }) {
  const { w } = useTexts()
  const [text, setText] = useState('')
  const [filter, setFilter] = useState({ q: '', source: '', department: '', status: '', level: '', page: 1 })
  const facets = useLoad(() => api.facets(session), 'facets')
  const list = useLoad(() => api.documents(session, { ...filter, pageSize: 12, sort: 'date' }), JSON.stringify(filter))
  useEffect(() => {
    const id = window.setTimeout(() => setFilter((f) => (f.q === text.trim() ? f : { ...f, q: text.trim(), page: 1 })), 300)
    return () => window.clearTimeout(id)
  }, [text])

  const select = (key: 'source' | 'department' | 'status' | 'level', label: string, options: [string, string, number][]) => (
    <select aria-label={label} value={filter[key]} onChange={(e) => setFilter({ ...filter, [key]: e.target.value, page: 1 })} className={cn(inputClass, 'w-auto min-w-0 flex-1 basis-36', filter[key] && 'border-primary')}>
      <option value="">{label}: {w.all}</option>
      {options.map(([v, l, n]) => <option key={v} value={v}>{l} ({n})</option>)}
    </select>
  )
  const f = facets.data
  const pages = list.data ? Math.max(1, Math.ceil(list.data.total / list.data.pageSize)) : 1

  return (
    <>
      <PageTitle title={w.docs.title} sub={w.docs.sub} />
      <Reveal delay={150} className="flex flex-col gap-3">
        <div className="relative">
          <Search className="pointer-events-none absolute inset-y-0 start-4 my-auto size-4 text-muted-foreground" aria-hidden="true" />
          <input type="search" dir="auto" value={text} onChange={(e) => setText(e.target.value)} placeholder={w.docs.search} aria-label={w.docs.search} className={cn(inputClass, 'h-13 rounded-xl ps-11 text-base')} />
        </div>
        <div className="flex flex-wrap gap-2">
          {select('source', w.f.source, f?.sources.map((x) => [x.key, w.sources[x.key] ?? x.key, x.count]) ?? [])}
          {select('department', w.f.department, f?.departments.map((x) => [x.key, w.depts[x.key] ?? x.key, x.count]) ?? [])}
          {select('status', w.f.status, f?.statuses.map((x) => [x.key, w.status[x.key] ?? x.key, x.count]) ?? [])}
          {select('level', w.f.level, f?.levels.filter((x) => x.key !== null).map((x) => [String(x.key), w.levels[x.key!], x.count]) ?? [])}
        </div>
      </Reveal>
      <p aria-live="polite" className="mt-8 border-b border-border pb-3 text-sm text-muted-foreground">{list.data ? <><b className="font-semibold text-foreground tabular-nums">{list.data.total}</b> {w.docs.found}</> : w.loading}</p>
      <Note error>{list.error}</Note>
      {list.data?.total === 0 && <Note>{w.docs.noMatch}</Note>}
      <div className={cn('transition-opacity duration-300', list.loading && 'opacity-50')}>{list.data?.rows.map((d) => <DocRow key={d.id} doc={d} onOpen={onOpen} />)}</div>
      {pages > 1 && (
        <div className="mt-6 flex items-center justify-between">
          <Button kind="outline" disabled={filter.page <= 1} onClick={() => setFilter({ ...filter, page: filter.page - 1 })}>{w.prev}</Button>
          <span className="text-sm text-muted-foreground tabular-nums" dir="ltr">{filter.page} / {pages}</span>
          <Button kind="outline" disabled={filter.page >= pages} onClick={() => setFilter({ ...filter, page: filter.page + 1 })}>{w.next}</Button>
        </div>
      )}
    </>
  )
}

/* Where the answer's sentence sits in a passage, so it can be marked. The snippet may be cut or have its letterhead
   removed, so it is looked for whole, then by its first words. */
function findQuote(text: string, quote?: string): [number, number] | null {
  const q = quote?.replace(/[\s.…]+$/, '').trim()
  if (!q) return null
  for (const part of [q, q.slice(0, 60), q.slice(0, 30)]) {
    const at = part.length >= 12 ? text.indexOf(part) : -1
    if (at >= 0) return [at, at + part.length]
  }
  return null
}

function marked(text: string, quote?: string): ReactNode {
  const at = findQuote(text, quote)
  if (!at) return text
  return <>{text.slice(0, at[0])}<mark className="rounded-sm bg-primary/15 px-0.5 text-foreground">{text.slice(at[0], at[1])}</mark>{text.slice(at[1])}</>
}

export function DocumentDrawer({ session, id, cite, onClose, onOpen }: { session: Session; id: string; cite?: Citation; onClose: () => void; onOpen: (id: string) => void }) {
  const { w } = useTexts()
  const { data, error } = useLoad(() => api.document(session, id), id)
  const d = data?.document
  // the cited passage: by its id, else the passage that holds the quoted sentence
  const citedId = data && cite ? (data.chunks.find((c) => c.id === cite.chunkId) ?? data.chunks.find((c) => findQuote(c.text, cite.snippet)))?.id : undefined
  const cited = useRef<HTMLParagraphElement>(null)
  useEffect(() => {
    if (citedId !== undefined) cited.current?.scrollIntoView({ block: 'center', behavior: 'smooth' })
  }, [citedId])
  return (
    <Drawer title={d?.title ?? (error || w.loading)} onClose={onClose}>
      {d && (
        <div className="flex flex-col gap-9">
          <div className="flex gap-1.5"><StatusChip status={d.status} /><LevelChip level={d.classificationLevel} /></div>
          <Facts rows={[
            [w.f.department, d.department && (w.depts[d.department] ?? d.department)], [w.f.owner, d.owner && <bdi key="o">{d.owner}</bdi>], [w.f.correspondent, d.correspondent && <bdi key="c">{d.correspondent}</bdi>],
            [w.f.version, d.versionLabel], [w.f.date, d.docDate], [w.f.ref, d.externalRef && <Path key="r">{d.externalRef}</Path>],
          ]} />
          {data.versions.length > 1 && (
            <section>
              <Heading>{w.docs.versions}</Heading>
              <ul className="mt-3 border-t border-border">
                {data.versions.map((v) => (
                  <li key={v.id}>
                    <button type="button" disabled={v.id === id} onClick={() => onOpen(v.id)} className="flex w-full items-center justify-between gap-3 border-b border-border py-3 text-start text-sm transition-colors enabled:hover:text-primary focus-visible:outline-2 focus-visible:outline-primary">
                      <span className="tabular-nums">{v.versionLabel} · {v.docDate}{v.id === id && <span className="text-muted-foreground"> · {w.docs.current}</span>}</span><StatusChip status={v.status} />
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {cite?.snippet && (
            <section>
              <Heading>{w.docs.cited}</Heading>
              <blockquote dir="auto" className="mt-3 rounded-lg border-s-4 border-primary bg-blush/60 px-4 py-3 text-[15px] leading-relaxed text-foreground">{cite.snippet}</blockquote>
              {cite.page ? <p className="mt-2 text-xs text-muted-foreground tabular-nums">{w.docs.page.replace('{n}', String(cite.page))}</p> : null}
            </section>
          )}
          <section>
            <Heading>{w.docs.text}</Heading>
            {data.chunks.length ? data.chunks.map((c) => c.id === citedId ? (
              <p key={c.id} ref={cited} dir="auto" className="mt-3 rounded-lg bg-blush/60 px-3 py-2 text-[15px] leading-relaxed whitespace-pre-line text-foreground ring-1 ring-primary/30">{marked(c.text, cite?.snippet)}</p>
            ) : <p key={c.id} dir="auto" className="mt-3 text-[15px] leading-relaxed whitespace-pre-line text-foreground/85">{c.text}</p>) : <Note>{w.docs.noText}</Note>}
          </section>
        </div>
      )}
    </Drawer>
  )
}
