'use client'

import { BadgeCheck, CircleHelp, Crosshair, FileSearch, FolderInput, Hash, History, Languages } from 'lucide-react'
import { useLang } from './hooks'
import { Reveal } from './reveal'

const ICONS = [Crosshair, CircleHelp, Hash, FileSearch, History, Languages, FolderInput, BadgeCheck]

export function Tips() {
  const { t } = useLang()

  return (
    <section id="tips" aria-labelledby="tips-title" className="py-24 md:py-36">
      <div className="mx-auto max-w-6xl px-5 md:px-10">
        <div className="flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
          <div className="flex flex-col gap-4">
            <Reveal>
              <p className="text-sm font-semibold text-primary">{t.tips.eyebrow}</p>
            </Reveal>
            <Reveal delay={100}>
              <h2
                id="tips-title"
                className="font-heading text-[clamp(2.25rem,5vw,4rem)] leading-[1.1] font-bold tracking-[-0.035em] text-balance text-foreground"
              >
                {t.tips.title}
              </h2>
            </Reveal>
          </div>
          <Reveal delay={240} className="md:max-w-sm">
            <p className="text-pretty text-lg leading-relaxed text-muted-foreground">{t.tips.sub}</p>
          </Reveal>
        </div>

        <ul className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {t.tips.items.map((tip, i) => {
            const Icon = ICONS[i]
            return (
              <li key={tip.title}>
                <Reveal delay={(i % 4) * 110} className="h-full">
                  <article className="group flex h-full flex-col gap-6 rounded-2xl border border-border p-6 transition-[border-color,background-color] duration-500 hover:border-primary/25 hover:bg-card/60">
                    <Icon
                      className="size-5 text-foreground/70 transition-colors duration-500 group-hover:text-primary"
                      strokeWidth={1.5}
                      aria-hidden="true"
                    />
                    <div className="flex flex-col gap-2">
                      <h3 className="font-heading text-lg font-semibold tracking-tight text-foreground">{tip.title}</h3>
                      <p className="text-[15px] leading-relaxed text-muted-foreground">{tip.desc}</p>
                    </div>
                    <p className="mt-auto border-t border-border pt-4 text-sm leading-relaxed text-foreground">
                      <span className="mb-1 block text-xs font-semibold text-primary">{tip.label}</span>
                      {tip.example}
                    </p>
                  </article>
                </Reveal>
              </li>
            )
          })}
        </ul>
      </div>
    </section>
  )
}
