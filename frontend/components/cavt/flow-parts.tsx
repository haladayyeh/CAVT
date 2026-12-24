'use client'

import { Check, FileText, Quote, Search } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { Dictionary } from './i18n'
import { CavtMark } from './logo'

type Flow = Dictionary['flow']
type Doc = Flow['docs'][number]

export const STAGE = { question: 0, search: 1, documents: 2, processing: 3, answer: 4 } as const

/* Milliseconds CAVT AI gets to leave the middle before the first document appears. */
export const DOCS_WAIT = 320

export function QuestionCard({ t, stage, animate }: { t: Flow; stage: number; animate: boolean }) {
  const words = t.question.split(' ')
  const sent = stage >= STAGE.search
  return (
    <div
      className={cn(
        'rounded-xl border bg-card p-5 shadow-[0_20px_50px_-30px_rgba(41,36,38,0.35)] transition-[transform,border-color] duration-1000 ease-[var(--ease-out-expo)]',
        sent ? 'border-primary/50 lg:-translate-y-1' : 'border-border',
      )}
    >
      <div className="mb-4 flex items-center justify-between gap-3 text-xs">
        <span className="font-medium text-muted-foreground">{t.questionLabel}</span>
        <span
          className={cn(
            'inline-flex items-center gap-1 rounded-md bg-blush px-2 py-0.5 font-medium text-burgundy transition-opacity duration-500',
            sent ? 'opacity-100' : 'opacity-0',
          )}
        >
          <Check className="size-3" aria-hidden="true" />
          {t.sent}
        </span>
      </div>
      <p className="font-heading text-xl leading-snug font-semibold tracking-tight text-pretty text-foreground md:text-2xl">
        {words.map((word, i) => (
          <span
            key={`${word}-${i}`}
            className={cn('q-word', animate && stage === STAGE.question && 'q-word-typing')}
            style={{ animationDelay: `${300 + i * 170}ms` }}
          >
            {word}{' '}
          </span>
        ))}
        {stage === STAGE.question && (
          <span aria-hidden="true" className="caret inline-block h-[1em] w-0.5 translate-y-1 bg-primary" />
        )}
      </p>
      <div
        className={cn(
          'grid transition-[grid-template-rows,opacity] duration-700',
          stage === STAGE.search ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0',
        )}
      >
        <div className="overflow-hidden">
          <p className="mt-4 flex items-center gap-2 border-t border-border pt-3 text-xs text-primary">
            <Search className="size-3.5" aria-hidden="true" />
            {t.searching}
            <span aria-hidden="true" className="search-dots inline-flex gap-0.5">
              <span />
              <span />
              <span />
            </span>
          </p>
        </div>
      </div>
    </div>
  )
}

export function DocCard({
  doc,
  index,
  stage,
  matchLabel,
}: {
  doc: Doc
  index: number
  stage: number
  matchLabel: string
}) {
  const appeared = stage >= STAGE.search
  const searching = stage === STAGE.search
  const matched = stage >= STAGE.documents && doc.relevant
  const dimmed = stage >= STAGE.documents && !doc.relevant
  const highlighted = matched && stage >= STAGE.documents

  return (
    <div
      className={cn(
        'relative overflow-hidden rounded-xl border bg-card p-3.5 transition-[opacity,transform,border-color,box-shadow] duration-700 ease-[var(--ease-out-expo)]',
        !appeared && 'translate-y-3 opacity-0',
        appeared && !dimmed && 'opacity-100',
        matched ? 'border-primary shadow-[0_18px_40px_-24px_rgba(170,19,28,0.55)]' : 'border-border',
        dimmed && 'opacity-40',
      )}
      style={{ transitionDelay: appeared && stage === STAGE.search ? `${DOCS_WAIT + index * 280}ms` : '0ms' }}
    >
      {searching && (
        <span
          aria-hidden="true"
          className="scan-line absolute inset-x-0 top-0 h-px bg-primary/70"
          style={{ animationDelay: `${index * 280}ms` }}
        />
      )}
      <div className="flex items-start gap-3">
        <span
          className={cn(
            'grid size-8 shrink-0 place-items-center rounded-md transition-colors duration-700',
            matched ? 'bg-primary text-primary-foreground' : 'bg-muted text-muted-foreground',
          )}
        >
          <FileText className="size-4" strokeWidth={1.75} aria-hidden="true" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <p className="truncate text-sm font-semibold text-foreground">{doc.title}</p>
          <p className="text-xs text-muted-foreground" dir="auto">
            {doc.meta}
          </p>
        </div>
        <span
          className={cn(
            'shrink-0 rounded-md bg-blush px-1.5 py-0.5 text-[11px] font-semibold text-burgundy transition-opacity duration-500',
            matched ? 'opacity-100' : 'opacity-0',
          )}
        >
          {matchLabel}
        </span>
      </div>
      {doc.relevant && (
        <div
          className={cn(
            'grid transition-[grid-template-rows,opacity] duration-700',
            highlighted ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0',
          )}
          style={{ transitionDelay: highlighted && stage === STAGE.documents ? `${300 + index * 250}ms` : '0ms' }}
        >
          <div className="overflow-hidden">
            <p dir="auto" className="mt-3 border-t border-dashed border-primary/30 pt-2.5 text-xs leading-relaxed text-foreground">
              <mark
                data-on={highlighted}
                className="passage-mark rounded-[3px] px-1 text-burgundy"
                style={{ transitionDelay: highlighted ? `${700 + index * 250}ms` : '0ms' }}
              >
                {doc.evidence}
              </mark>
            </p>
          </div>
        </div>
      )}
    </div>
  )
}

export function AiCore({ stage, status, animate }: { stage: number; status: string; animate: boolean }) {
  const processing = stage === STAGE.processing
  const active = stage >= STAGE.processing
  return (
    <div className="flex flex-col items-center gap-4">
      <div className="relative grid size-32 place-items-center">
        <svg
          viewBox="0 0 128 128"
          className={cn('absolute inset-0 size-full', animate && 'orbit', processing && 'orbit-fast')}
          aria-hidden="true"
        >
          <circle cx="64" cy="64" r="61" fill="none" stroke="var(--primary)" strokeOpacity="0.35" strokeWidth="1" strokeDasharray="2 7" />
          <circle cx="64" cy="3" r="3" fill="var(--primary)" />
        </svg>
        {processing && animate && (
          <>
            <span aria-hidden="true" className="ring-pulse absolute inset-5 rounded-full border border-primary" />
            <span aria-hidden="true" className="ring-pulse absolute inset-5 rounded-full border border-primary [animation-delay:0.9s]" />
          </>
        )}
        <div
          className={cn(
            'relative grid size-20 place-items-center rounded-full border transition-[background-color,border-color,color,box-shadow] duration-700',
            active
              ? 'border-primary bg-primary text-primary-foreground shadow-[0_18px_40px_-18px_rgba(170,19,28,0.7)]'
              : 'border-border bg-card text-primary',
          )}
        >
          <CavtMark className="h-8" />
        </div>
      </div>
      <div className="flex flex-col items-center gap-1 text-center">
        <span dir="ltr" className="font-heading text-sm font-bold tracking-wide text-foreground">
          CAVT AI
        </span>
        <span aria-live="polite" className="text-xs text-muted-foreground">
          {status}
        </span>
      </div>
    </div>
  )
}

export function AnswerPanel({ t, stage }: { t: Flow; stage: number }) {
  const shown = stage >= STAGE.answer
  const words = t.answer.split(' ')
  const citationsDelay = 500 + words.length * 45
  return (
    <div
      className={cn(
        'rounded-xl border bg-card p-5 transition-[border-color,box-shadow] duration-700 md:p-6',
        shown ? 'border-primary/40 shadow-[0_30px_70px_-36px_rgba(122,14,21,0.5)]' : 'border-border',
      )}
    >
      <div className="mb-4 flex items-center gap-2">
        <span className="grid size-6 place-items-center rounded-md bg-primary text-primary-foreground">
          <CavtMark className="h-3.5" />
        </span>
        <span className="text-xs font-medium text-muted-foreground">{t.answerLabel}</span>
      </div>

      <div className="grid">
        <div
          aria-hidden="true"
          className={cn('col-start-1 row-start-1 flex flex-col gap-2.5 transition-opacity duration-500', shown ? 'opacity-0' : 'opacity-100')}
        >
          {['w-full', 'w-11/12', 'w-full', 'w-4/5', 'w-2/3'].map((w, i) => (
            <span key={i} className={cn('skeleton-bar h-3 rounded-full', w, stage === STAGE.processing && 'skeleton-active')} />
          ))}
        </div>
        <p className="col-start-1 row-start-1 text-[15px] leading-relaxed text-foreground">
          {words.map((word, i) => (
            <span
              key={`${word}-${i}`}
              className={cn('transition-[opacity,filter] duration-500', shown ? 'opacity-100 blur-0' : 'opacity-0 blur-[3px]')}
              style={{ transitionDelay: shown ? `${350 + i * 45}ms` : '0ms' }}
            >
              {word}{' '}
            </span>
          ))}
        </p>
      </div>

      <div
        className={cn('mt-5 border-t border-border pt-4 transition-opacity duration-700', shown ? 'opacity-100' : 'opacity-0')}
        style={{ transitionDelay: shown ? `${citationsDelay}ms` : '0ms' }}
      >
        <p className="mb-2 text-xs font-medium text-muted-foreground">{t.sources}</p>
        <ul className="flex flex-col gap-1.5">
          {t.citations.map((c, i) => (
            <li
              key={c}
              className={cn(
                'inline-flex items-center gap-2 rounded-md border border-primary/20 bg-blush/60 px-2 py-1 text-xs text-burgundy transition-[opacity,transform] duration-500',
                shown ? 'opacity-100' : 'translate-y-1 opacity-0',
              )}
              style={{ transitionDelay: shown ? `${citationsDelay + 150 + i * 160}ms` : '0ms' }}
            >
              <Quote className="size-3 shrink-0" aria-hidden="true" />
              <span className="font-semibold tabular-nums">[{i + 1}]</span>
              <span className="truncate">{c}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}

export function FlowPath({
  d,
  drawn,
  tone = 'red',
  particles = false,
  delay = 0,
}: {
  d: string
  drawn: boolean
  tone?: 'red' | 'muted'
  particles?: boolean
  delay?: number
}) {
  const color = tone === 'red' ? 'var(--primary)' : 'var(--input)'
  return (
    <g>
      <path d={d} fill="none" stroke="var(--border)" strokeWidth="1" strokeDasharray="2 6" />
      <path
        d={d}
        fill="none"
        stroke={color}
        strokeWidth={tone === 'red' ? 1.5 : 1}
        strokeLinecap="round"
        pathLength={1}
        strokeDasharray="1"
        strokeDashoffset={drawn ? 0 : 1}
        className="flow-path"
        style={{ opacity: drawn ? 1 : 0, transitionDelay: drawn ? `${delay}ms` : '0ms' }}
      />
      {particles &&
        [0, 0.45, 0.9].map((offset) => (
          <circle key={offset} r="3" fill={color} opacity="0">
            <animate
              attributeName="opacity"
              values="0;1;1;0"
              keyTimes="0;0.15;0.85;1"
              dur="1.4s"
              begin={`${offset + delay / 1000}s`}
              repeatCount="indefinite"
            />
            <animateMotion
              dur="1.4s"
              begin={`${offset + delay / 1000}s`}
              repeatCount="indefinite"
              path={d}
              keyPoints="0;1"
              keyTimes="0;1"
              calcMode="spline"
              keySplines="0.4 0 0.2 1"
            />
          </circle>
        ))}
    </g>
  )
}
