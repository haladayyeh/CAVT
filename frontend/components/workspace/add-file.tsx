'use client'

import { FileText, Upload } from 'lucide-react'
import { useRef, useState, type DragEvent, type FormEvent } from 'react'
import { Reveal } from '@/components/cavt/reveal'
import { api, type Action, type Filing, type Session, type Upload as Uploaded } from '@/lib/cavt-api'
import { cn } from '@/lib/utils'
import { Button, Chip, errorText, Facts, Field, Heading, inputClass, LevelChip, Note, PageTitle, Panel, Path, ReviewChip, useLoad, useTexts } from './ui'

/* A suggestion made by ingest names its department and level suggestedDepartment / suggestedLevel
   (ai-service/ingest/adapters.py); one made by an upload names them department / level. Both are read. */
export const filingOf = (json?: string): Filing => {
  try {
    const raw = JSON.parse(json ?? '{}') as Filing & { suggestedDepartment?: string | null; suggestedLevel?: number | null }
    return { ...raw, department: raw.department ?? raw.suggestedDepartment, level: raw.level ?? raw.suggestedLevel }
  } catch {
    return {}
  }
}

export function FilingFacts({ filing }: { filing: Filing }) {
  const { w } = useTexts()
  return (
    <Facts rows={[
      [w.f.folder, <Path key="p">{filing.suggestedFolder}</Path>],
      [w.f.department, filing.department && (w.depts[filing.department] ?? filing.department)],
      [w.f.owner, filing.owner && <bdi key="o">{filing.owner}</bdi>],
      [w.f.level, <LevelChip key="l" level={filing.level} />],
      [w.f.confidence, filing.confidence !== undefined && `${Math.round(filing.confidence * 100)}%`],
    ]} />
  )
}

export function AddFile({ session }: { session: Session }) {
  const { w } = useTexts()
  const input = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const [over, setOver] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [done, setDone] = useState<Uploaded | null>(null)
  const mine = useLoad(() => api.actions(session, 'all').then((all) => all.filter((a) => a.proposedBy === session.username && a.type === 'file_document')), 'mine')

  const choose = (next?: File) => {
    if (!next) return
    setDone(null)
    setError(next.size > 10 * 1024 * 1024 ? w.file.tooBig : '')
    setFile(next.size > 10 * 1024 * 1024 ? null : next)
  }
  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!file) return
    setBusy(true)
    setError('')
    try {
      setDone(await api.upload(session, file, title))
      setFile(null)
      setTitle('')
      if (input.current) input.current.value = ''
      mine.reload()
    } catch (err) {
      setError(errorText(err, w))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageTitle title={w.file.title} sub={w.file.sub} />
      <div className="grid items-start gap-10 lg:grid-cols-[1.1fr_1fr] lg:gap-14">
        <Reveal delay={150}>
          <form onSubmit={submit} className="flex flex-col gap-5">
            <label
              onDragOver={(e: DragEvent) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
              onDrop={(e: DragEvent) => { e.preventDefault(); setOver(false); choose(e.dataTransfer.files[0]) }}
              className={cn('flex cursor-pointer flex-col items-center gap-3 rounded-2xl border border-dashed px-6 py-14 text-center transition-colors duration-500 focus-within:border-primary hover:border-primary hover:bg-ivory', over || file ? 'border-primary bg-ivory' : 'border-input')}
            >
              <span className={cn('grid size-12 place-items-center rounded-xl transition-colors duration-500', file ? 'bg-primary text-primary-foreground' : 'bg-blush text-burgundy')}>
                {file ? <FileText className="size-5" strokeWidth={1.5} aria-hidden="true" /> : <Upload className="size-5" strokeWidth={1.5} aria-hidden="true" />}
              </span>
              <bdi className="font-heading text-lg font-semibold text-foreground">{file?.name ?? w.file.drop}</bdi>
              <span className="text-sm text-muted-foreground">{file ? `${Math.max(1, Math.round(file.size / 1024))} KB` : w.file.types}</span>
              <input ref={input} type="file" accept=".docx,.pdf,.txt,.md" className="sr-only" onChange={(e) => choose(e.target.files?.[0])} />
            </label>
            <Field label={w.file.name}><input dir="auto" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={300} className={inputClass} /></Field>
            <Button type="submit" disabled={!file || busy} className="h-12">{busy ? w.file.busy : w.file.submit}</Button>
            {error && <p role="alert" className="text-sm text-primary">{error}</p>}
          </form>
          {done && (
            <Reveal visible className="mt-8">
              <Panel className="border-primary/40">
                <div className="mb-5 flex flex-wrap items-center justify-between gap-2"><Heading>{w.file.suggestion}</Heading><Chip tone="amber">{w.file.sent} #{done.actionId}</Chip></div>
                <FilingFacts filing={done.suggestion} />
                <p className="mt-5 border-t border-border pt-4 text-sm leading-relaxed text-foreground/75">{done.suggestion.guideLine ? <bdi>{done.suggestion.guideLine}</bdi> : w.file.noRule}</p>
              </Panel>
            </Reveal>
          )}
        </Reveal>
        <Reveal delay={280}>
          <Heading>{w.file.mine}</Heading>
          <MyFiles items={mine.data} error={mine.error} />
        </Reveal>
      </div>
    </>
  )
}

function MyFiles({ items, error }: { items?: Action[]; error: string }) {
  const { w } = useTexts()
  if (error) return <Note error>{error}</Note>
  if (!items) return <Note>{w.loading}</Note>
  if (!items.length) return <Note>{w.file.mineEmpty}</Note>
  return (
    <ul className="mt-5 border-t border-border">
      {items.map((a) => (
        <li key={a.id} className="flex items-start justify-between gap-4 border-b border-border py-4">
          <div className="min-w-0">
            <span className="block font-semibold text-foreground"><bdi>{filingOf(a.payload).title}</bdi></span>
            <span className="mt-0.5 block text-muted-foreground"><Path>{filingOf(a.finalPayload ?? a.payload).suggestedFolder}</Path></span>
            {a.reviewNote && <span className="mt-1 block text-sm text-foreground/75">{w.approve.reviewed} {a.reviewer}: <bdi>{a.reviewNote}</bdi></span>}
          </div>
          <ReviewChip status={a.status} />
        </li>
      ))}
    </ul>
  )
}
