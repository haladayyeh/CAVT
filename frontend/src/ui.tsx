import { AlertTriangle, BookOpenCheck, Building2, CircleCheck, CircleHelp, Globe, History, Lock, PencilLine, ShieldAlert, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import { useLang } from './i18n'

// Shared building blocks of the CAVT design system (tokens and surfaces in index.css).

const STATUS: Record<string, { cls: string; icon: LucideIcon }> = {
  approved: { cls: 'bg-emerald-50 text-emerald-800 ring-emerald-600/20', icon: CircleCheck },
  draft: { cls: 'bg-amber-50 text-amber-800 ring-amber-600/25', icon: PencilLine },
  superseded: { cls: 'bg-stone-100 text-stone-500 ring-stone-400/30', icon: History },
  unknown: { cls: 'bg-orange-50 text-orange-800 ring-orange-600/25', icon: CircleHelp },
}

export function StatusBadge({ status }: { status?: string }) {
  const { t } = useLang()
  if (!status) return null
  const s = STATUS[status] ?? { cls: 'bg-stone-100 ring-stone-300', icon: CircleHelp }
  const Icon = s.icon
  return (
    <span className={`chip ring-1 ring-inset ${s.cls}`}>
      <Icon className="h-3 w-3" aria-hidden="true" />
      <span className={status === 'superseded' ? 'line-through decoration-stone-400' : ''}>{t.status[status] ?? status}</span>
    </span>
  )
}

const LEVEL: { cls: string; icon: LucideIcon }[] = [
  { cls: 'bg-sky-50 text-sky-800 ring-sky-600/20', icon: Globe },
  { cls: 'bg-stone-100 text-stone-700 ring-stone-400/30', icon: Building2 },
  { cls: 'bg-violet-50 text-violet-800 ring-violet-600/20', icon: Lock },
  { cls: 'bg-brand-50 text-brand-700 ring-brand-600/25', icon: ShieldAlert },
]

export function LevelBadge({ level }: { level?: number | null }) {
  const { t } = useLang()
  if (level === null || level === undefined)
    return <span className="chip bg-brand-50 text-brand-700 ring-1 ring-inset ring-brand-600/25"><ShieldAlert className="h-3 w-3" aria-hidden="true" />{t.notClassified}</span>
  const l = LEVEL[level]
  const Icon = l.icon
  return <span className={`chip ring-1 ring-inset ${l.cls}`}><Icon className="h-3 w-3" aria-hidden="true" />{t.levels[level]}</span>
}

export function Warn({ children }: { children: ReactNode }) {
  return (
    <span className="chip bg-amber-50 text-amber-800 ring-1 ring-inset ring-amber-600/25">
      <AlertTriangle className="h-3 w-3" aria-hidden="true" />{children}
    </span>
  )
}

// Glass panel. `tone` picks the surface: glass (default), tint (brand-tinted glass), plain (no glass, for nesting).
export function Card({ children, className = '', tone = 'glass' }: { children: ReactNode; className?: string; tone?: 'glass' | 'tint' | 'plain' }) {
  const surface = tone === 'tint' ? 'glass-tint' : tone === 'plain' ? 'rounded-2xl bg-white/70 ring-1 ring-brand-800/[0.07]' : 'glass'
  return <div className={`${surface} p-5 ${className}`}>{children}</div>
}

export function SectionTitle({ children, icon: Icon, action }: { children: ReactNode; icon?: LucideIcon; action?: ReactNode }) {
  return (
    <div className="mb-3 flex items-center justify-between gap-2">
      <h3 className="flex items-center gap-2 text-[0.95rem] font-semibold text-ink">
        {Icon && <span className="grid h-7 w-7 place-items-center rounded-lg bg-brand-100 text-brand-700"><Icon className="h-4 w-4" aria-hidden="true" /></span>}
        {children}
      </h3>
      {action}
    </div>
  )
}

// The header of each page: eyebrow, title, one line of context, and the page's actions.
export function PageHeader({ eyebrow, title, subtitle, actions }: { eyebrow?: string; title: ReactNode; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <header data-reveal className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        {eyebrow && <p className="eyebrow mb-1">{eyebrow}</p>}
        <h1 className="text-2xl font-semibold tracking-tight text-ink md:text-[1.7rem]">{title}</h1>
        {subtitle && <p className="mt-1 max-w-2xl text-sm text-stone-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  )
}

export function ErrorText({ error }: { error?: string }) {
  return error ? (
    <p role="alert" className="flex items-start gap-2 rounded-xl bg-brand-50 px-3 py-2 text-sm text-brand-700 ring-1 ring-brand-600/20">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />{error}
    </p>
  ) : null
}

export function EmptyState({ icon: Icon, title, hint, action }: { icon: LucideIcon; title: string; hint?: string; action?: ReactNode }) {
  return (
    <div className="grid place-items-center gap-2 px-6 py-10 text-center">
      <span className="grid h-12 w-12 place-items-center rounded-2xl bg-brand-100/80 text-brand-600 ring-1 ring-brand-600/10"><Icon className="h-6 w-6" aria-hidden="true" /></span>
      <p className="font-medium text-ink">{title}</p>
      {hint && <p className="max-w-sm text-sm text-stone-500">{hint}</p>}
      {action}
    </div>
  )
}

export function Skeleton({ className = '' }: { className?: string }) {
  return <div className={`skeleton ${className}`} aria-hidden="true" />
}

export function Confidence({ value }: { value?: number }) {
  if (value === undefined) return null
  const pct = Math.round(value * 100)
  const color = value >= 0.8 ? 'bg-emerald-600' : value >= 0.5 ? 'bg-amber-500' : 'bg-brand-600'
  return (
    <span className="inline-flex items-center gap-2" role="meter" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
      <span className="h-1.5 w-24 overflow-hidden rounded-full bg-brand-800/10"><span data-bar className={`block h-full rounded-full ${color}`} style={{ width: `${pct}%` }} /></span>
      <span className="text-sm font-medium tabular-nums">{pct}%</span>
    </span>
  )
}

export function fmtDate(d?: string) {
  return d ? d.slice(0, 10) : ''
}

export function GuideRule({ line, guide }: { line?: string; guide?: string }) {
  const { t } = useLang()
  if (!line) return <p className="rounded-xl bg-orange-50 p-3 text-xs text-orange-800 ring-1 ring-orange-600/20">{t.fl.noRule}</p>
  return (
    <figure className="rounded-xl border-s-4 border-brand-600 bg-white/70 p-3 text-xs text-stone-600 ring-1 ring-brand-800/[0.07]">
      <figcaption className="flex items-center gap-1.5 font-medium text-brand-700"><BookOpenCheck className="h-3.5 w-3.5" aria-hidden="true" />{t.fl.guideRule}{guide && <span dir="auto" className="font-normal text-stone-400"> · {guide}</span>}</figcaption>
      <blockquote dir="rtl" className="mt-1.5 text-start text-sm leading-relaxed text-ink">«{line}»</blockquote>
    </figure>
  )
}

// Definition list row used by detail panels.
export function Meta({ label, children, mono }: { label: string; children: ReactNode; mono?: boolean }) {
  return (
    <>
      <dt className="text-stone-500">{label}</dt>
      <dd className="min-w-0">{mono ? <span dir="ltr" className="break-all font-mono text-xs">{children}</span> : <bdi>{children}</bdi>}</dd>
    </>
  )
}
