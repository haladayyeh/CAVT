'use client'

import { Reveal } from '@/components/cavt/reveal'
import { api, type Session } from '@/lib/cavt-api'
import { Chip, Note, PageTitle, useLoad, useTexts } from './ui'

export function Followups({ session, onOpen }: { session: Session; onOpen: (id: string) => void }) {
  const { w } = useTexts()
  const { data, error } = useLoad(() => api.followups(session), 'followups')
  return (
    <>
      <PageTitle title={w.follow.title} sub={w.follow.sub} />
      <Note error>{error}</Note>
      {!data && !error && <Note>{w.loading}</Note>}
      {data?.length === 0 && <Note>{w.follow.none}</Note>}
      <ul className="border-t border-border">
        {data?.map(({ document: d, certainty, overdue }, i) => (
          <li key={d.id}>
            <Reveal delay={Math.min(i, 6) * 70}>
              <button type="button" onClick={() => onOpen(d.id)} className="group flex w-full flex-col gap-2 border-b border-border py-5 text-start focus-visible:outline-2 focus-visible:outline-primary sm:flex-row sm:items-center sm:gap-6">
                <span className="w-28 shrink-0 text-sm text-muted-foreground tabular-nums">{d.docDate}</span>
                <span className="min-w-0 flex-1">
                  <span className="block text-lg font-semibold text-foreground transition-colors group-hover:text-primary"><bdi>{d.title}</bdi></span>
                  <span className="mt-0.5 block text-sm text-muted-foreground"><bdi>{d.correspondent}</bdi>{d.dueDate && ` · ${w.follow.due} ${d.dueDate}`}</span>
                </span>
                <span className="flex gap-1.5">
                  {overdue && <Chip tone="strong">{w.follow.overdue}</Chip>}
                  <Chip tone={certainty === 'confirmed_pending' ? 'red' : 'amber'}>{certainty === 'confirmed_pending' ? w.follow.confirmed : w.follow.uncertain}</Chip>
                </span>
              </button>
            </Reveal>
          </li>
        ))}
      </ul>
    </>
  )
}
