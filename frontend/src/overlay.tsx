import gsap from 'gsap'
import { CircleCheck, Info, TriangleAlert, X } from 'lucide-react'
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { useLang } from './i18n'
import { playExit, useArrive, useOverlayEnter } from './motion'

// Overlays: a drawer (document panel), a confirmation dialog, and toasts. All animate in and out with GSAP,
// trap Escape, return focus, and do nothing fancy when the OS asks for reduced motion.

function useEscape(onEscape: () => void) {
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if (e.key === 'Escape') onEscape() }
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [onEscape])
}

export function Drawer({ label, closeLabel, onClose, header, children }: { label: string; closeLabel: string; onClose: () => void; header: ReactNode; children: ReactNode }) {
  const { lang } = useLang()
  const root = useRef<HTMLDivElement>(null)
  const rtl = lang === 'ar'
  useOverlayEnter(root, 'side', rtl)
  const close = useCallback(() => playExit(root.current, 'side', rtl, onClose), [onClose, rtl])
  useEscape(close)
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null
    root.current?.querySelector<HTMLElement>('[data-autofocus]')?.focus()
    return () => before?.focus?.()
  }, [])
  return (
    <div ref={root} className="fixed inset-0 z-40">
      <div data-backdrop className="absolute inset-0 bg-brand-900/20 backdrop-blur-[2px]" onClick={close} />
      <aside data-panel role="dialog" aria-modal="true" aria-label={label}
        className="glass-strong absolute inset-y-0 end-0 flex w-full max-w-lg flex-col rounded-s-3xl">
        <header className="flex items-start justify-between gap-3 border-b border-brand-800/[0.07] p-5">
          <div className="min-w-0">{header}</div>
          <button data-autofocus onClick={close} className="btn btn-ghost h-9 w-9 shrink-0 rounded-xl p-0" aria-label={closeLabel}><X className="h-4 w-4" /></button>
        </header>
        {children}
      </aside>
    </div>
  )
}

export type ConfirmSpec = { title: string; body?: ReactNode; confirm: string; tone?: 'primary' | 'success' | 'danger'; onConfirm: () => Promise<void> | void }

export function ConfirmDialog({ spec, onClose }: { spec: ConfirmSpec; onClose: () => void }) {
  const { t, lang } = useLang()
  const root = useRef<HTMLDivElement>(null)
  const [busy, setBusy] = useState(false)
  const rtl = lang === 'ar'
  useOverlayEnter(root, 'center', rtl)
  const close = useCallback(() => playExit(root.current, 'center', rtl, onClose), [onClose, rtl])
  useEscape(close)
  useEffect(() => { root.current?.querySelector<HTMLElement>('[data-autofocus]')?.focus() }, [])
  const tone = spec.tone === 'danger' ? 'btn-danger' : spec.tone === 'success' ? 'btn-success' : 'btn-primary'
  async function go() {
    setBusy(true)
    try { await spec.onConfirm() } finally { setBusy(false); close() }
  }
  return (
    <div ref={root} className="fixed inset-0 z-50 grid place-items-center p-4">
      <div data-backdrop className="absolute inset-0 bg-brand-900/25 backdrop-blur-sm" onClick={close} />
      <div data-panel role="alertdialog" aria-modal="true" aria-labelledby="confirm-title"
        className="glass-strong relative w-full max-w-md rounded-3xl p-6">
        <h2 id="confirm-title" data-reveal className="text-lg font-semibold">{spec.title}</h2>
        {spec.body && <div data-reveal className="mt-2 text-sm text-stone-600">{spec.body}</div>}
        <div data-reveal className="mt-6 flex justify-end gap-2">
          <button onClick={close} className="btn btn-ghost">{t.cancel}</button>
          <button data-autofocus onClick={go} disabled={busy} className={`btn ${tone}`}>{spec.confirm}</button>
        </div>
      </div>
    </div>
  )
}

// ---------- Toasts ----------
type Toast = { id: number; text: string; tone: 'success' | 'info' | 'error' }
const ToastCtx = createContext<(text: string, tone?: Toast['tone']) => void>(() => {})
export const useToast = () => useContext(ToastCtx)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([])
  const stack = useRef<HTMLDivElement>(null)
  const next = useRef(1)
  useArrive(stack, '[data-toast]', [toasts.length])

  const remove = useCallback((id: number) => {
    const el = stack.current?.querySelector(`[data-toast="${id}"]`)
    const done = () => setToasts(ts => ts.filter(x => x.id !== id))
    if (!el || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return done()
    gsap.to(el, { autoAlpha: 0, y: 8, scale: 0.97, duration: 0.2, ease: 'power2.in', onComplete: done })
  }, [])
  const push = useCallback((text: string, tone: Toast['tone'] = 'success') => {
    const id = next.current++
    setToasts(ts => [...ts.slice(-3), { id, text, tone }])
    setTimeout(() => remove(id), 4500)
  }, [remove])

  const icon = { success: CircleCheck, info: Info, error: TriangleAlert }
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div ref={stack} aria-live="polite" className="pointer-events-none fixed bottom-4 end-4 z-[60] flex w-[min(24rem,calc(100vw-2rem))] flex-col gap-2">
        {toasts.map(x => {
          const Icon = icon[x.tone]
          return (
            <div key={x.id} data-toast={x.id} role={x.tone === 'error' ? 'alert' : 'status'}
              className="glass-strong pointer-events-auto flex items-start gap-3 rounded-2xl p-3 text-sm">
              <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${x.tone === 'error' ? 'text-brand-600' : x.tone === 'info' ? 'text-sky-700' : 'text-emerald-700'}`} aria-hidden="true" />
              <p className="flex-1">{x.text}</p>
              <button onClick={() => remove(x.id)} className="rounded-md p-0.5 text-stone-400 hover:text-ink" aria-label="×"><X className="h-4 w-4" /></button>
            </div>
          )
        })}
      </div>
    </ToastCtx.Provider>
  )
}
