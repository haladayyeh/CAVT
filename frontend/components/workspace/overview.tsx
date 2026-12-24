'use client'

import { Reveal } from '@/components/cavt/reveal'
import { api, type Session } from '@/lib/cavt-api'
import type { Page } from './shell'
import { DocRow } from './documents'
import { formatTime, Heading, Note, PageTitle, personName, useLoad, useTexts } from './ui'

export function Overview({ session, onOpen, go }: { session: Session; onOpen: (id: string) => void; go: (p: Page) => void }) {
  const { w, lang } = useTexts()
  const { data, error } = useLoad(() => api.dashboard(session), 'dashboard')
  const title = <>{w.home.hello}{lang === 'ar' ? '، ' : ', '}<span className="text-primary">{personName(session.displayName, lang)}.</span></>
  if (!data) return <><PageTitle title={title} />{error ? <Note error>{error}</Note> : <Note>{w.loading}</Note>}</>

  const { totals } = data
  const big: [number, string, Page][] = [[totals.documents, w.home.visible, 'docs'], [data.followups.total, w.home.open, 'followups'], [data.approvals.toReview, w.home.review, 'approvals']]
  const most = Math.max(1, ...data.byDepartment.map((d) => d.count))
  const statuses: [string, number][] = [['approved', totals.approved], ['draft', totals.drafts], ['superseded', totals.superseded], ['unknown', totals.unconfirmed]]
  const bars = (rows: [string, number][], max: number) => (
    <ul className="mt-5 flex flex-col gap-4">
      {rows.map(([label, n]) => (
        <li key={label} className="text-sm">
          <div className="flex justify-between gap-3"><span className="text-foreground">{label}</span><span className="font-semibold tabular-nums">{n}</span></div>
          <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-muted"><div className="grow-bar h-full rounded-full bg-primary" style={{ width: `${(n / max) * 100}%` }} /></div>
        </li>
      ))}
    </ul>
  )

  return (
    <>
      <PageTitle title={title} />
      <ul className="grid gap-x-8 gap-y-8 sm:grid-cols-3">
        {big.map(([n, label, page], i) => (
          <li key={page}>
            <Reveal delay={120 + i * 110}>
              <button type="button" onClick={() => go(page)} className="group w-full border-t border-primary pt-5 text-start focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary">
                <span className="block font-heading text-6xl font-bold tracking-[-0.04em] text-foreground tabular-nums transition-colors group-hover:text-primary md:text-7xl">{n}</span>
                <span className="mt-2 block text-muted-foreground">{label}</span>
              </button>
            </Reveal>
          </li>
        ))}
      </ul>
      <div className="mt-20 grid gap-14 lg:grid-cols-2 lg:gap-16">
        <Reveal><Heading>{w.home.byDept}</Heading>{bars(data.byDepartment.map((d) => [w.depts[d.key] ?? d.key, d.count]), most)}</Reveal>
        <Reveal delay={100}><Heading>{w.home.byStatus}</Heading>{bars(statuses.map(([k, n]) => [w.status[k], n]), Math.max(1, totals.documents))}</Reveal>
        <Reveal><Heading>{w.home.recent}</Heading><div className="mt-3 border-t border-border">{data.recentDocuments.slice(0, 6).map((d) => <DocRow key={d.id} doc={d} onOpen={onOpen} />)}</div></Reveal>
        <Reveal delay={100}>
          <Heading>{w.home.activity}</Heading>
          {data.recentActivity.length === 0 && <Note>{w.none}</Note>}
          <ol className="mt-3 border-t border-border">
            {data.recentActivity.map((a, i) => (
              <li key={i} className="flex flex-wrap justify-between gap-x-4 border-b border-border py-4 text-[15px]">
                <span><bdi className="font-semibold">{a.username}</bdi> <span className="text-foreground/75">{w.actions[a.action] ?? a.action}</span></span>
                <span className="text-sm text-muted-foreground">{formatTime(a.at, lang)}</span>
              </li>
            ))}
          </ol>
        </Reveal>
      </div>
    </>
  )
}
