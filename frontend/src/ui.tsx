import type { ReactNode } from 'react'
import { useLang } from './i18n'

const STATUS_STYLE: Record<string, string> = {
  approved: 'bg-emerald-100 text-emerald-800',
  draft: 'bg-amber-100 text-amber-800',
  superseded: 'bg-slate-200 text-slate-500 line-through',
  unknown: 'bg-orange-100 text-orange-800',
}

export function StatusBadge({ status }: { status?: string }) {
  const { t } = useLang()
  if (!status) return null
  return <span className={`rounded px-1.5 py-0.5 text-xs ${STATUS_STYLE[status] ?? 'bg-slate-100'}`}>{t.status[status] ?? status}</span>
}

const LEVEL_STYLE = ['bg-sky-100 text-sky-800', 'bg-slate-100 text-slate-700', 'bg-violet-100 text-violet-800', 'bg-red-100 text-red-800']

export function LevelBadge({ level }: { level?: number | null }) {
  const { t } = useLang()
  if (level === null || level === undefined)
    return <span className="rounded bg-red-50 px-1.5 py-0.5 text-xs text-red-700">{t.notClassified}</span>
  return <span className={`rounded px-1.5 py-0.5 text-xs ${LEVEL_STYLE[level]}`}>{t.levels[level]}</span>
}

export function Warn({ children }: { children: ReactNode }) {
  return <span className="inline-block rounded bg-amber-100 px-2 py-0.5 text-sm text-amber-800">⚠ {children}</span>
}

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200 ${className}`}>{children}</div>
}

export function ErrorText({ error }: { error?: string }) {
  return error ? <p className="text-sm text-red-600">{error}</p> : null
}

export function Confidence({ value }: { value?: number }) {
  if (value === undefined) return null
  const pct = Math.round(value * 100)
  const color = value >= 0.8 ? 'bg-emerald-500' : value >= 0.5 ? 'bg-amber-500' : 'bg-red-500'
  return (
    <span className="inline-flex items-center gap-2">
      <span className="h-2 w-24 overflow-hidden rounded bg-slate-200"><span className={`block h-full ${color}`} style={{ width: `${pct}%` }} /></span>
      <span className="text-sm tabular-nums">{pct}%</span>
    </span>
  )
}

export function fmtDate(d?: string) {
  return d ? d.slice(0, 10) : ''
}

export function GuideRule({ line, guide }: { line?: string; guide?: string }) {
  const { t } = useLang()
  if (!line) return <p className="rounded bg-orange-50 p-2 text-xs text-orange-800">{t.fl.noRule}</p>
  return (
    <div className="rounded bg-slate-50 p-2 text-xs text-slate-600">
      <span className="font-medium">{t.fl.guideRule}</span>{guide && <span dir="auto" className="text-slate-400"> · {guide}</span>}
      <p dir="rtl" className="mt-1 text-start text-sm text-slate-800">«{line}»</p>
    </div>
  )
}
