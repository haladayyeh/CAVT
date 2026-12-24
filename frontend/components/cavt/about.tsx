'use client'

import { FolderInput, Handshake, MessagesSquare, TimerReset } from 'lucide-react'
import { cn } from '@/lib/utils'
import { useLang } from './hooks'
import { Reveal } from './reveal'

const ICONS = [MessagesSquare, Handshake, FolderInput, TimerReset]

export function About() {
  const { t, lang } = useLang()
  return (
    <section id="about" aria-labelledby="about-title" className="pt-28 pb-16 md:pt-40">
      <div className="mx-auto flex max-w-5xl flex-col items-center gap-8 px-5 text-center md:px-10">
        <Reveal>
          <p className="text-sm font-semibold text-primary">{t.about.eyebrow}</p>
        </Reveal>
        <Reveal delay={100}>
          <h2
            id="about-title"
            className={cn(
              'font-heading text-[clamp(2.25rem,5.6vw,4.75rem)] font-bold text-balance text-foreground',
              lang === 'ar' ? 'leading-[1.35]' : 'leading-[1.08] tracking-[-0.035em]',
            )}
          >
            {t.about.statement[0]} <span className="text-primary">{t.about.statement[1]}</span>
          </h2>
        </Reveal>
        <Reveal delay={240} className="flex flex-col items-center gap-8">
          <span aria-hidden="true" className="h-px w-12 bg-primary" />
          <p className="max-w-2xl text-pretty text-lg leading-relaxed text-foreground/75 md:text-xl">{t.about.body}</p>
        </Reveal>
      </div>

      <div className="mx-auto mt-20 flex max-w-6xl flex-col gap-16 px-5 md:mt-28 md:px-10">
        <div>
          <Reveal>
            <h3 className="font-heading text-2xl font-semibold tracking-tight text-foreground">{t.about.doesTitle}</h3>
          </Reveal>
          <ul className="mt-8 grid gap-x-8 gap-y-10 sm:grid-cols-2 lg:grid-cols-4">
            {t.about.does.map((item, i) => {
              const Icon = ICONS[i]
              return (
                <li key={item.title}>
                  <Reveal delay={i * 100} className="flex flex-col gap-3 border-t border-primary pt-5">
                    <Icon className="size-5 text-primary" strokeWidth={1.5} aria-hidden="true" />
                    <h4 className="font-heading text-lg font-semibold tracking-tight text-foreground">{item.title}</h4>
                    <p className="text-[15px] leading-relaxed text-muted-foreground">{item.desc}</p>
                  </Reveal>
                </li>
              )
            })}
          </ul>
        </div>

        <div>
          <Reveal>
            <h3 className="font-heading text-2xl font-semibold tracking-tight text-foreground">{t.about.trustTitle}</h3>
          </Reveal>
          <dl className="mt-8 grid gap-x-12 md:grid-cols-2">
            {t.about.trust.map((item, i) => (
              <Reveal key={item.title} delay={(i % 2) * 100} className="border-t border-border py-6">
                <dt className="font-heading text-lg font-semibold tracking-tight text-foreground">{item.title}</dt>
                <dd className="mt-1.5 text-[15px] leading-relaxed text-muted-foreground">{item.desc}</dd>
              </Reveal>
            ))}
          </dl>
        </div>
      </div>
    </section>
  )
}
