'use client'

import { useState } from 'react'
import { Reveal } from '@/components/cavt/reveal'
import { api, type Session } from '@/lib/cavt-api'
import { cn } from '@/lib/utils'
import { Button, Chip, Heading, Note, PageTitle, StatusChip, useLoad, useTexts } from './ui'

export function Partners({ session, onOpen, onAsk }: { session: Session; onOpen: (id: string) => void; onAsk: (q: string) => void }) {
  const { w, lang } = useTexts()
  const list = useLoad(() => api.partners(session), 'partners')
  const [picked, setPicked] = useState('')
  const partner = list.data?.find((p) => p.name === picked) ?? list.data?.[0]
  const trail = useLoad(() => (partner ? api.partner(session, partner.name) : Promise.resolve(null)), partner?.name ?? '-')
  const shown = (p: { name: string; aliases: string[] }) => (lang === 'ar' ? [p.name, ...p.aliases].find((n) => /[\u0600-\u06FF]/.test(n)) : undefined) ?? p.name

  return (
    <>
      <PageTitle title={w.partners.title} sub={w.partners.sub} />
      <Note error>{list.error}</Note>
      {!list.data && !list.error && <Note>{w.loading}</Note>}
      {list.data?.length === 0 && <Note>{w.none}</Note>}
      {partner && (
        <div className="grid items-start gap-10 lg:grid-cols-[18rem_1fr] lg:gap-14">
          <Reveal delay={150}>
            <ul className="border-t border-border">
              {list.data!.map((p) => (
                <li key={p.name}>
                  <button type="button" aria-pressed={p === partner} onClick={() => setPicked(p.name)} className={cn('flex w-full flex-col gap-0.5 border-b border-border border-s-2 py-3.5 ps-4 text-start transition-colors focus-visible:outline-2 focus-visible:outline-primary', p === partner ? 'border-s-primary' : 'border-s-transparent hover:border-s-primary/40')}>
                    <bdi className={cn('font-semibold', p === partner ? 'text-primary' : 'text-foreground')}>{shown(p)}</bdi>
                    <span className="text-sm text-muted-foreground">{p.documents} {w.partners.docs}{p.awaitingReply > 0 && ` · ${p.awaitingReply} ${w.partners.waiting}`}</span>
                  </button>
                </li>
              ))}
            </ul>
          </Reveal>
          <Reveal delay={280}>
            <div className="flex flex-wrap items-center justify-between gap-4">
              <Heading><bdi>{shown(partner)}</bdi></Heading>
              <Button onClick={() => onAsk(w.partners.askQ.replace('{name}', shown(partner)))}>{w.partners.ask}</Button>
            </div>
            <Note error>{trail.error}</Note>
            <ol className={cn('relative mt-8 flex flex-col gap-8 border-s border-border transition-opacity', trail.loading && 'opacity-50')}>
              {trail.data?.documents.map((d) => (
                <li key={d.id} className="relative ps-7">
                  <span aria-hidden="true" className={cn('absolute -start-[5px] top-2 size-2.5 rounded-full', d.direction === 'incoming' ? 'bg-primary' : 'border-2 border-primary bg-background')} />
                  <button type="button" onClick={() => onOpen(d.id)} className="group text-start focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary">
                    <span className="text-sm text-muted-foreground tabular-nums">{d.docDate}</span>
                    <span className="mt-0.5 block text-lg font-semibold text-foreground transition-colors group-hover:text-primary"><bdi>{d.title}</bdi></span>
                  </button>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <Chip>{d.docType === 'minutes' ? w.partners.minutes : d.direction === 'incoming' ? w.partners.incoming : w.partners.outgoing}</Chip>
                    <StatusChip status={d.status} />
                  </div>
                </li>
              ))}
            </ol>
          </Reveal>
        </div>
      )}
    </>
  )
}
