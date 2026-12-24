'use client'

import { Check, X } from 'lucide-react'
import { useState } from 'react'
import { Reveal } from '@/components/cavt/reveal'
import { api, type Action, type Rule, type Session } from '@/lib/cavt-api'
import { FilingFacts, filingOf } from './add-file'
import { Button, errorText, Field, formatTime, Heading, inputClass, Note, PageTitle, Panel, ReviewChip, Tabs, useLoad, useTexts } from './ui'

export function Approvals({ session }: { session: Session }) {
  const { w } = useTexts()
  const [show, setShow] = useState<'pending' | 'all'>('pending')
  const { data, error, reload } = useLoad(() => api.actions(session, show), show)
  const rules = useLoad(() => api.rules(session), 'rules')
  return (
    <>
      <PageTitle title={w.approve.title} sub={w.approve.sub} action={<Tabs label={w.approve.title} value={show} onChange={setShow} options={[['pending', w.approve.waiting], ['all', w.approve.all]]} />} />
      <Note error>{error}</Note>
      {!data && !error && <Note>{w.loading}</Note>}
      {data?.length === 0 && <Note>{w.approve.none}</Note>}
      <ul className="grid gap-4 lg:grid-cols-2">
        {data?.map((a, i) => <li key={a.id}><Reveal delay={Math.min(i, 5) * 90} className="h-full"><Item session={session} action={a} rules={rules.data ?? []} onDone={reload} /></Reveal></li>)}
      </ul>
    </>
  )
}

function Item({ session, action, rules, onDone }: { session: Session; action: Action; rules: Rule[]; onDone: () => void }) {
  const { w, lang } = useTexts()
  const proposal = filingOf(action.payload)
  const [note, setNote] = useState('')
  const [ruleId, setRuleId] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const rule = rules.find((r) => r.id === ruleId)
  // a suggestion made by ingest holds no title: the document's own title is shown (the reviewer may open it)
  const named = useLoad(() => (proposal.title || !action.documentId ? Promise.resolve(null) : api.document(session, action.documentId).then((d) => d.document.title).catch(() => null)), `title-${action.id}`)
  const shown = rule ? { ...proposal, suggestedFolder: rule.folder, department: rule.department, owner: rule.owner, level: rule.level, tags: rule.tags, confidence: undefined } : action.finalPayload ? { ...proposal, ...filingOf(action.finalPayload) } : proposal

  async function decide(approve: boolean) {
    setBusy(true)
    setError('')
    try {
      await api.review(session, action.id, approve, note, approve && rule ? { suggestedFolder: rule.folder, department: rule.department, owner: rule.owner, level: rule.level, tags: rule.tags } : undefined)
      onDone()
    } catch (e) {
      setError(errorText(e, w))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Panel className="flex h-full flex-col gap-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <Heading><bdi>{proposal.title ?? named.data ?? w.approve.untitled}</bdi></Heading>
          <p className="mt-1 text-sm text-muted-foreground">{w.approve.by} <bdi>{action.proposedBy}</bdi> · {formatTime(action.createdAt, lang)}</p>
        </div>
        <ReviewChip status={action.status} />
      </div>
      <FilingFacts filing={shown} />
      {proposal.guideLine && !rule && <p className="border-t border-dashed border-primary/30 pt-4 text-sm leading-relaxed text-foreground/75"><bdi>{proposal.guideLine}</bdi></p>}
      {action.reviewer && <p className="text-sm text-muted-foreground">{w.approve.reviewed} <bdi>{action.reviewer}</bdi>{action.reviewNote && <>: <bdi>{action.reviewNote}</bdi></>}</p>}
      {action.canReview && (
        <div className="mt-auto flex flex-col gap-4 border-t border-border pt-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={w.approve.change}>
              <select value={ruleId} onChange={(e) => setRuleId(e.target.value)} className={inputClass}>
                <option value="">—</option>
                {rules.filter((r) => r.department).map((r) => <option key={r.id} value={r.id}>{w.depts[r.department!]} · {r.folder.split('/').pop()}</option>)}
              </select>
            </Field>
            <Field label={w.approve.note}><input dir="auto" value={note} onChange={(e) => setNote(e.target.value)} maxLength={300} className={inputClass} /></Field>
          </div>
          <div className="flex gap-2">
            <Button disabled={busy} onClick={() => void decide(true)} className="flex-1"><Check className="size-4" aria-hidden="true" />{w.approve.approve}</Button>
            <Button kind="outline" disabled={busy} onClick={() => void decide(false)}><X className="size-4" aria-hidden="true" />{w.approve.reject}</Button>
          </div>
          {error && <p role="alert" className="text-sm text-primary">{error}</p>}
        </div>
      )}
    </Panel>
  )
}
