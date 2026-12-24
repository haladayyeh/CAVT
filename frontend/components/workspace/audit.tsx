'use client'

import { useState } from 'react'
import { Reveal } from '@/components/cavt/reveal'
import { api, type Session } from '@/lib/cavt-api'
import { cn } from '@/lib/utils'
import { formatTime, inputClass, Note, PageTitle, useLoad, useTexts } from './ui'

const seconds = (ms?: number) => (ms === undefined || ms === null ? '—' : `${(ms / 1000).toFixed(1)} s`)

export function Audit({ session }: { session: Session }) {
  const { w, lang } = useTexts()
  const [user, setUser] = useState('')
  const log = useLoad(() => api.audit(session), 'audit')
  const metrics = useLoad(() => api.metrics(session), 'metrics')
  const m = metrics.data
  const rows = log.data?.filter((a) => a.username.toLowerCase().includes(user.trim().toLowerCase()))
  return (
    <>
      <PageTitle title={w.audit.title} sub={w.audit.sub} action={<input value={user} onChange={(e) => setUser(e.target.value)} placeholder={w.audit.search} aria-label={w.audit.search} className={cn(inputClass, 'md:w-60')} />} />
      <Reveal delay={120}>
        <dl className="mb-14 grid grid-cols-2 gap-8 lg:grid-cols-4">
          {([[m?.answers ?? '—', w.audit.answers], [seconds(m?.p50Ms), w.audit.median], [seconds(m?.p95Ms), w.audit.p95], [m?.users ?? '—', w.audit.users]] as const).map(([v, l]) => (
            <div key={l} className="flex flex-col-reverse justify-end border-t border-primary pt-4"><dt className="mt-1 text-sm text-muted-foreground">{l}</dt><dd dir="ltr" className="font-heading text-4xl font-bold tracking-tight text-foreground tabular-nums rtl:text-right">{v}</dd></div>
          ))}
        </dl>
      </Reveal>
      <Note error>{log.error}</Note>
      {!rows && !log.error && <Note>{w.loading}</Note>}
      {rows?.length === 0 && <Note>{w.none}</Note>}
      {!!rows?.length && (
        <Reveal>
          <ol className="border-t border-border">
            {rows.map((a) => (
              <li key={a.id} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 border-b border-border py-3.5 text-[15px]">
                <span><bdi className="font-semibold">{a.username}</bdi> <span className={a.action === 'login_failed' ? 'text-primary' : 'text-foreground/75'}>{w.actions[a.action] ?? a.action}</span></span>
                <span className="text-sm text-muted-foreground">{formatTime(a.at, lang)}</span>
              </li>
            ))}
          </ol>
        </Reveal>
      )}
    </>
  )
}
