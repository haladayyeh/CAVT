'use client'

import { Pause, Play, RotateCcw } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react'
import { cn } from '@/lib/utils'
import { AiCore, AnswerPanel, DOCS_WAIT, DocCard, FlowPath, QuestionCard, STAGE } from './flow-parts'
import { useLang, useReducedMotion } from './hooks'
import { Reveal } from './reveal'
import { glideToY } from './smooth-scroll'

/* Time spent in each stage before advancing; the final answer stage holds. */
const STAGE_MS = [2600, 2700, 2900, 3000]
const LAST = STAGE.answer
const START_RATIO = 0.3

/* On a screen that fits the whole diagram it stays put and scrolling walks through the stages.
   Smaller screens keep the version that plays by itself. */
const PINNED_QUERY = ['(min-width: 1024px) and (min-height: 768px)', '(min-width: 1200px) and (min-height: 650px)']
  .map((size) => `${size} and (prefers-reduced-motion: no-preference)`)
  .join(', ')
const STAGE_PX = 380 // scrolling per stage
const HEADER = 80

function usePinned() {
  return useSyncExternalStore(
    (callback) => {
      const mql = window.matchMedia(PINNED_QUERY)
      mql.addEventListener('change', callback)
      return () => mql.removeEventListener('change', callback)
    },
    () => window.matchMedia(PINNED_QUERY).matches,
    () => false,
  )
}

type Point = { x: number; y: number }
type Geometry = { w: number; h: number; q: Point; docs: Point[]; core: Point; answer: Point; middle: Point }

function curve(a: Point, b: Point) {
  const dx = b.x - a.x
  const dy = b.y - a.y
  if (Math.abs(dx) > Math.abs(dy)) {
    const mx = a.x + dx / 2
    return `M ${a.x} ${a.y} C ${mx} ${a.y}, ${mx} ${b.y}, ${b.x} ${b.y}`
  }
  const my = a.y + dy / 2
  return `M ${a.x} ${a.y} C ${a.x} ${my}, ${b.x} ${my}, ${b.x} ${b.y}`
}

export function DocumentsFlow() {
  const { t, lang } = useLang()
  const reduced = useReducedMotion()
  const pinned = usePinned()
  const [stage, setStage] = useState<number>(STAGE.question)
  const [playing, setPlaying] = useState(false)
  const [started, setStarted] = useState(false)

  const trackRef = useRef<HTMLDivElement>(null)
  const stagesRef = useRef<HTMLOListElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const questionRef = useRef<HTMLDivElement>(null)
  const docRefs = useRef<(HTMLDivElement | null)[]>([])
  const coreRef = useRef<HTMLDivElement>(null)
  const answerRef = useRef<HTMLDivElement>(null)
  const [geo, setGeo] = useState<Geometry | null>(null)

  const animate = !reduced && (pinned ? started : playing)
  /* Reduced motion: show the complete journey statically until a stage is picked. */
  const shownStage = reduced && !started ? LAST : stage
  const finished = shownStage === LAST

  const replay = useCallback(() => {
    setStage(STAGE.question)
    setPlaying(true)
  }, [])

  // Start once the visualization is meaningfully on screen; re-arm after it fully leaves.
  useEffect(() => {
    const el = containerRef.current
    if (!el || reduced) return
    let armed = true
    const observer = new IntersectionObserver(
      ([entry]) => {
        const visibleShare = entry.intersectionRect.height / Math.min(entry.boundingClientRect.height, window.innerHeight)
        if (armed && entry.isIntersecting && visibleShare >= START_RATIO) {
          armed = false
          setStarted(true)
          if (!pinned) replay()
        } else if (!entry.isIntersecting) {
          armed = true
          if (pinned) setStarted(false)
        }
      },
      { threshold: [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75, 1] },
    )
    observer.observe(el)
    return () => observer.disconnect()
  }, [reduced, pinned, replay])

  // Pinned: the distance scrolled inside the track decides the stage and how full its line is.
  useEffect(() => {
    if (!pinned) return
    setPlaying(false)
    const follow = () => {
      const track = trackRef.current
      if (!track) return
      const at = Math.max(0, HEADER - track.getBoundingClientRect().top) / STAGE_PX
      const next = Math.min(LAST, Math.floor(at))
      setStage(next)
      stagesRef.current?.style.setProperty('--stage-fill', String(Math.min(1, at - next)))
    }
    follow()
    addEventListener('scroll', follow, { passive: true })
    addEventListener('resize', follow)
    return () => {
      removeEventListener('scroll', follow)
      removeEventListener('resize', follow)
    }
  }, [pinned])

  useEffect(() => {
    if (pinned) return
    if (!animate || stage >= LAST) {
      if (stage >= LAST) setPlaying(false)
      return
    }
    const id = window.setTimeout(() => setStage((s) => Math.min(s + 1, LAST)), STAGE_MS[stage])
    return () => window.clearTimeout(id)
  }, [animate, stage, pinned])

  useLayoutEffect(() => {
    const container = containerRef.current
    if (!container) return
    const measure = () => {
      const c = container.getBoundingClientRect()
      const center = (el: Element | null): Point => {
        if (!el) return { x: 0, y: 0 }
        const r = el.getBoundingClientRect()
        return { x: r.left - c.left + r.width / 2, y: r.top - c.top + r.height / 2 }
      }
      const q = center(questionRef.current), core = center(coreRef.current), answer = center(answerRef.current)
      // Where CAVT AI waits while there are no documents yet: halfway between the question and the answer cards.
      const qBox = questionRef.current?.getBoundingClientRect(), aBox = answerRef.current?.getBoundingClientRect()
      let middle = core
      if (qBox && aBox) {
        if (Math.abs(answer.x - q.x) > 100) middle = { x: (Math.min(qBox.right, aBox.right) + Math.max(qBox.left, aBox.left)) / 2 - c.left, y: core.y }
        else middle = { x: core.x, y: (qBox.bottom + aBox.top) / 2 - c.top }
      }
      setGeo({
        w: c.width,
        h: c.height,
        q,
        docs: docRefs.current.map(center),
        core,
        answer,
        middle,
      })
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(container)
    container.addEventListener('transitionend', measure)
    return () => {
      observer.disconnect()
      container.removeEventListener('transitionend', measure)
    }
  }, [lang, shownStage])

  const selectStage = (i: number) => {
    if (pinned) {
      const track = trackRef.current
      if (track) glideToY(track.getBoundingClientRect().top + scrollY - HEADER + (i + 0.5) * STAGE_PX)
      return
    }
    setStarted(true)
    setPlaying(false)
    setStage(i)
  }

  const togglePlayback = () => {
    setStarted(true)
    if (finished) replay()
    else setPlaying((p) => !p)
  }

  const waiting = shownStage === STAGE.question
  const relevantIdx = t.flow.docs.flatMap((d, i) => (d.relevant ? [i] : []))
  const controlLabel = finished ? t.flow.replay : playing ? t.flow.pause : t.flow.play
  const ControlIcon = finished ? RotateCcw : playing ? Pause : Play

  return (
    <section id="how" aria-labelledby="how-title" className={cn('relative pt-24 md:pt-32', pinned ? 'pb-10' : 'pb-24 md:pb-32')}>
      <div className="mx-auto max-w-7xl px-5 md:px-10">
        <div className="mx-auto flex max-w-3xl flex-col items-center gap-5 text-center">
          <Reveal>
            <p className="text-sm font-semibold text-primary">{t.flow.eyebrow}</p>
          </Reveal>
          <Reveal delay={100}>
            <h2
              id="how-title"
              className="font-heading text-[clamp(2.25rem,5.6vw,4.5rem)] leading-[1.1] font-bold tracking-[-0.035em] text-balance text-foreground"
            >
              {t.flow.title}
            </h2>
          </Reveal>
          <Reveal delay={260}>
            <p className="max-w-xl text-pretty text-lg leading-relaxed text-muted-foreground">{t.flow.desc}</p>
          </Reveal>
        </div>

        <div ref={trackRef} style={pinned ? { height: `calc(100svh - ${HEADER}px + ${(LAST + 1) * STAGE_PX}px)` } : undefined}>
          <div className={cn(pinned && 'sticky top-20 flex h-[calc(100svh-5rem)] flex-col justify-center')}>
            <Reveal delay={200} className={cn('flex items-center gap-4 border-y border-border py-3', !pinned && 'mt-14 md:mt-16')}>
              <ol ref={stagesRef} aria-label={t.flow.stagesLabel} className="grid flex-1 grid-cols-5 gap-1">
                {t.flow.stages.map((label, i) => {
                  const active = shownStage === i
                  const timed = !pinned && animate && active && i < LAST
                  return (
                    <li key={label}>
                      <button
                        type="button"
                        onClick={() => selectStage(i)}
                        aria-current={active ? 'step' : undefined}
                        className={cn(
                          'flex w-full flex-col gap-2 rounded-md px-1.5 py-1.5 text-start transition-colors focus-visible:outline-2 focus-visible:outline-primary md:px-2',
                          active ? 'text-foreground' : 'text-muted-foreground hover:text-foreground',
                        )}
                      >
                        <span className="flex items-baseline gap-2 text-sm">
                          <span className={cn('text-xs tabular-nums', shownStage >= i ? 'text-primary' : '')}>
                            {String(i + 1).padStart(2, '0')}
                          </span>
                          <span className="hidden font-medium sm:inline">{label}</span>
                        </span>
                        <span className="relative block h-0.5 w-full overflow-hidden rounded-full bg-border">
                          {shownStage > i && <span className="absolute inset-0 bg-primary/40" />}
                          {active && (
                            <span
                              key={`${stage}-${timed}`}
                              className={cn('absolute inset-0 bg-primary', timed && 'stage-progress')}
                              style={
                                timed
                                  ? { animationDuration: `${STAGE_MS[i]}ms` }
                                  : pinned
                                    ? { width: 'calc(var(--stage-fill, 0) * 100%)', insetInlineEnd: 'auto' }
                                    : undefined
                              }
                            />
                          )}
                        </span>
                      </button>
                    </li>
                  )
                })}
              </ol>
              {!reduced && !pinned && (
                <button
                  type="button"
                  onClick={togglePlayback}
                  aria-label={controlLabel}
                  title={controlLabel}
                  className="grid size-9 shrink-0 place-items-center rounded-md border border-border bg-card text-foreground transition-colors hover:border-primary hover:text-primary focus-visible:outline-2 focus-visible:outline-primary"
                >
                  <ControlIcon className="size-4" aria-hidden="true" />
                </button>
              )}
            </Reveal>
            <p className="sr-only" aria-live="polite">
              {t.flow.stages[shownStage]}: {t.flow.status[shownStage]}
            </p>
            {/* Every explanation shares one grid cell, so the height never jumps between stages. */}
            <Reveal className={cn('mx-auto mt-6 grid max-w-2xl text-center', pinned && '[@media_(max-height:760px)]:mt-3')}>
              {t.flow.stageInfo.map((info, i) => (
                <p
                  key={info}
                  aria-hidden={shownStage !== i}
                  className={cn(
                    'col-start-1 row-start-1 text-pretty text-[15px] leading-relaxed text-foreground/80 transition-[opacity,transform] duration-500 ease-[var(--ease-out-expo)]',
                    shownStage === i ? 'opacity-100' : 'translate-y-1.5 opacity-0',
                  )}
                >
                  {info}
                </p>
              ))}
            </Reveal>

            <div
              ref={containerRef}
              className={cn(
                'relative mt-12 grid gap-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)_auto_minmax(0,1.25fr)] lg:items-center lg:gap-10',
                // Room for the opened passages from the start, so nothing above moves when they appear.
                pinned && 'min-h-[31.5rem] min-[1200px]:min-h-[26.5rem] lg:mt-10 [@media_(max-height:760px)]:mt-3!',
              )}
            >
              {geo && (
                <svg
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-0 overflow-visible"
                  width={geo.w}
                  height={geo.h}
                  viewBox={`0 0 ${geo.w} ${geo.h}`}
                >
                  <g className="transition-opacity duration-500" opacity={waiting ? 1 : 0}>
                    <FlowPath d={curve(geo.q, geo.middle)} drawn={false} />
                    <FlowPath d={curve(geo.middle, geo.answer)} drawn={false} />
                  </g>
                  <g className="transition-opacity duration-500" opacity={waiting ? 0 : 1}>
                    {geo.docs.map((d, i) => {
                      const relevant = t.flow.docs[i]?.relevant
                      return (
                        <FlowPath
                          key={`q-${i}`}
                          d={curve(geo.q, d)}
                          drawn={shownStage === STAGE.search || (shownStage >= STAGE.documents && !!relevant)}
                          tone={shownStage >= STAGE.documents && relevant ? 'red' : 'muted'}
                          particles={animate && shownStage === STAGE.search}
                          delay={shownStage === STAGE.search ? DOCS_WAIT + i * 280 : 0}
                        />
                      )
                    })}
                    {relevantIdx.map((i, n) => (
                      <FlowPath
                        key={`c-${i}`}
                        d={curve(geo.docs[i] ?? geo.core, geo.core)}
                        drawn={shownStage >= STAGE.processing}
                        particles={animate && shownStage === STAGE.processing}
                        delay={shownStage === STAGE.processing ? n * 200 : 0}
                      />
                    ))}
                    <FlowPath
                      d={curve(geo.core, geo.answer)}
                      drawn={shownStage >= STAGE.answer}
                      particles={!reduced && shownStage === STAGE.answer && started}
                    />
                  </g>
                </svg>
              )}

              <div ref={questionRef} className="relative">
                <Reveal><QuestionCard t={t.flow} stage={shownStage} animate={animate} /></Reveal>
              </div>

              <div className="relative grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-1">
                {t.flow.docs.map((doc, i) => (
                  <div
                    key={doc.title}
                    ref={(el) => {
                      docRefs.current[i] = el
                    }}
                  >
                    <Reveal delay={i * 90} visible={pinned || undefined}><DocCard doc={doc} index={i} stage={shownStage} matchLabel={t.flow.match} /></Reveal>
                  </div>
                ))}
              </div>

              <div ref={coreRef} className="relative z-10 justify-self-center">
                {/* Waits in the middle, then makes room for the documents. The outer box stays put, so it can be measured. */}
                <div
                  className="transition-transform duration-1000 ease-[var(--ease-out-expo)] motion-reduce:transition-none"
                  style={{ transform: waiting && geo ? `translate(${geo.middle.x - geo.core.x}px, ${geo.middle.y - geo.core.y}px)` : 'none' }}
                >
                  <Reveal delay={180}><AiCore stage={shownStage} status={t.flow.status[shownStage]} animate={!reduced} /></Reveal>
                </div>
              </div>

              <div ref={answerRef} className="relative">
                <Reveal delay={280}><AnswerPanel t={t.flow} stage={shownStage} /></Reveal>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
