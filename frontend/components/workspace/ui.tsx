'use client'

import { X } from 'lucide-react'
import { useCallback, useEffect, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from 'react'
import { useLang } from '@/components/cavt/hooks'
import { Reveal } from '@/components/cavt/reveal'
import { ApiError } from '@/lib/cavt-api'
import { cn } from '@/lib/utils'
import { workspace } from './i18n'

export function useTexts() {
  const { lang } = useLang()
  return { w: workspace[lang], lang }
}

/* Loads once per key; reload() repeats it. */
export function useLoad<T>(load: () => Promise<T>, key: string) {
  const { w } = useTexts()
  const [state, setState] = useState<{ key: string; data?: T; error?: boolean; busy?: boolean }>({ key: '' })
  const [turn, setTurn] = useState(0)
  const latest = useRef(load)
  useEffect(() => {
    latest.current = load
  })
  useEffect(() => {
    let live = true
    latest.current().then((data) => live && setState({ key, data }), () => live && setState((s) => ({ ...s, key, error: true })))
    return () => {
      live = false
    }
  }, [key, turn])
  return { data: state.data, error: state.error ? w.failed : '', loading: state.key !== key, reload: useCallback(() => setTurn((n) => n + 1), []) }
}

export const errorText = (e: unknown, w: { failed: string; tooMany: string }) =>
  e instanceof ApiError && e.status === 429 ? w.tooMany : e instanceof ApiError && e.status === 400 ? e.message : w.failed

export function PageTitle({ title, sub, action }: { title: ReactNode; sub?: string; action?: ReactNode }) {
  const { lang } = useTexts()
  return (
    <div className="mb-10 flex flex-col gap-5 md:mb-14 md:flex-row md:items-end md:justify-between">
      <Reveal className="flex flex-col gap-3">
        <h1 className={cn('font-heading text-[clamp(2.25rem,5vw,3.75rem)] font-bold text-balance text-foreground', lang === 'ar' ? 'leading-[1.3]' : 'leading-[1.08] tracking-[-0.035em]')}>{title}</h1>
        {sub && <p className="max-w-xl text-lg leading-relaxed text-pretty text-muted-foreground">{sub}</p>}
      </Reveal>
      {action && <Reveal delay={120}>{action}</Reveal>}
    </div>
  )
}

export function Heading({ children, id }: { children: ReactNode; id?: string }) {
  return <h2 id={id} className="font-heading text-xl font-semibold tracking-tight text-foreground">{children}</h2>
}

export function Button({ kind = 'primary', className, ...props }: { kind?: 'primary' | 'outline' | 'quiet' } & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      {...props}
      className={cn(
        'inline-flex h-11 items-center justify-center gap-2 rounded-lg px-5 text-sm font-semibold transition-[background-color,border-color,color,transform] duration-300 active:scale-[0.985] disabled:pointer-events-none disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary',
        kind === 'primary' && 'bg-primary text-primary-foreground shadow-[0_10px_24px_-12px_rgba(165,29,53,0.6)] hover:bg-primary-hover',
        kind === 'outline' && 'border border-input bg-card text-foreground hover:border-primary hover:text-primary',
        kind === 'quiet' && 'px-3 text-muted-foreground hover:text-primary',
        className,
      )}
    />
  )
}

export function Panel({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn('rounded-2xl border border-border bg-card p-5 md:p-6', className)}>{children}</div>
}

const TONES = {
  red: 'bg-blush text-burgundy', plain: 'bg-muted text-foreground/75', strong: 'bg-primary text-primary-foreground',
  green: 'bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200', amber: 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200',
}
export function Chip({ tone = 'plain', children }: { tone?: keyof typeof TONES; children: ReactNode }) {
  return <span className={cn('inline-flex shrink-0 items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium whitespace-nowrap', TONES[tone])}>{children}</span>
}
export function StatusChip({ status }: { status?: string }) {
  const { w } = useTexts()
  if (!status) return null
  return <Chip tone={status === 'approved' ? 'green' : status === 'draft' || status === 'unknown' ? 'amber' : 'plain'}>{w.status[status] ?? status}</Chip>
}
export function LevelChip({ level }: { level?: number | null }) {
  const { w } = useTexts()
  return <Chip tone={level === 3 || level === null || level === undefined ? 'red' : 'plain'}>{level === null || level === undefined ? w.unclassified : w.levels[level]}</Chip>
}
export function ReviewChip({ status }: { status: string }) {
  const { w } = useTexts()
  return <Chip tone={status === 'pending' ? 'amber' : status === 'rejected' ? 'red' : 'green'}>{w.states[status] ?? status}</Chip>
}

export const inputClass =
  'h-11 w-full rounded-lg border border-input bg-card px-3.5 text-sm text-foreground outline-none transition-[border-color,box-shadow] duration-300 placeholder:text-muted-foreground focus:border-primary focus:ring-4 focus:ring-primary/10 disabled:opacity-60'

export function Field({ label, children, className }: { label: string; children: ReactNode; className?: string }) {
  return (
    <label className={cn('flex flex-col gap-1.5 text-[13px] font-medium text-foreground/80', className)}>
      {label}
      {children}
    </label>
  )
}

export function Note({ children, error }: { children: ReactNode; error?: boolean }) {
  if (!children) return null
  return <p role={error ? 'alert' : 'status'} className={cn('py-6 text-[15px]', error ? 'text-primary' : 'text-muted-foreground')}>{children}</p>
}

export function Tabs<T extends string>({ value, options, onChange, label }: { value: T; options: [T, string][]; onChange: (v: T) => void; label: string }) {
  return (
    <div role="group" aria-label={label} className="inline-flex gap-1 rounded-lg bg-muted p-1">
      {options.map(([key, text]) => (
        <button key={key} type="button" aria-pressed={value === key} onClick={() => onChange(key)}
          className={cn('rounded-md px-3.5 py-1.5 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-primary', value === key ? 'bg-card text-primary shadow-sm' : 'text-muted-foreground hover:text-foreground')}>
          {text}
        </button>
      ))}
    </div>
  )
}

export function Facts({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[auto_1fr] items-baseline gap-x-6 gap-y-2.5 text-sm">
      {rows.filter(([, v]) => v !== undefined && v !== null && v !== '').map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-muted-foreground">{k}</dt>
          <dd className="min-w-0 break-words text-foreground">{v}</dd>
        </div>
      ))}
    </dl>
  )
}
/* Folder paths are always left to right, but keep the page's alignment. */
export const Path = ({ children }: { children: ReactNode }) => <bdi dir="ltr" className="font-mono text-[13px] break-all">{children}</bdi>

export function Drawer({ title, onClose, children }: { title: ReactNode; onClose: () => void; children: ReactNode }) {
  const { w } = useTexts()
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (!ref.current?.open) ref.current?.showModal()
  }, [])
  return (
    <dialog ref={ref} onClose={onClose} onClick={(e) => e.target === ref.current && ref.current?.close()}
      className="drawer fixed inset-y-0 start-auto end-0 m-0 h-dvh max-h-none w-full max-w-lg border-s border-border bg-background text-foreground">
      <div className="flex min-h-full flex-col p-6 md:p-8">
        <div className="mb-6 flex items-start justify-between gap-4">
          <h2 className="font-heading text-2xl leading-snug font-bold tracking-tight text-balance"><bdi>{title}</bdi></h2>
          <button type="button" onClick={() => ref.current?.close()} aria-label={w.close} className="grid size-9 shrink-0 place-items-center rounded-full text-muted-foreground transition-colors hover:bg-muted hover:text-primary focus-visible:outline-2 focus-visible:outline-primary">
            <X className="size-4" aria-hidden="true" />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  )
}

export function formatTime(at: string, lang: string) {
  return new Date(at).toLocaleString(lang === 'ar' ? 'ar-JO-u-nu-latn' : 'en-GB', { dateStyle: 'medium', timeStyle: 'short' })
}
export const personName = (displayName: string, lang: string) => displayName.split(' · ')[lang === 'ar' ? 0 : 1] ?? displayName
