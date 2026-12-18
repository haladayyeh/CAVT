import { useGSAP } from '@gsap/react'
import gsap from 'gsap'
import { ArrowRight, KeyRound, ShieldCheck, Sparkles, UserRound } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { api, type DemoUser, type Session } from './api'
import { LangToggle, useLang } from './i18n'
import { withMotion } from './motion'

// Sign-in: CAVT brand panel (logo and the kickoff deck's illustration) beside a glass sign-in card.
export function Login({ onLogin, notice }: { onLogin: (s: Session) => void; notice?: string }) {
  const { t, lang } = useLang()
  const [users, setUsers] = useState<DemoUser[]>([])
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState('')
  const root = useRef<HTMLDivElement>(null)
  useEffect(() => { api.demoUsers().then(setUsers).catch(() => setError(t.apiDown)) }, [t.apiDown])

  useGSAP(() => withMotion(() => {
    const dir = lang === 'ar' ? 1 : -1
    gsap.timeline({ defaults: { ease: 'expo.out' } })
      .from('[data-brand]', { xPercent: 6 * dir, autoAlpha: 0, duration: 0.9 })
      .from('[data-hero]', { scale: 0.94, autoAlpha: 0, duration: 1.1 }, 0.1)
      .from('[data-brand-line]', { y: 14, autoAlpha: 0, duration: 0.6, stagger: 0.08 }, 0.25)
      .from('[data-card]', { y: 24, autoAlpha: 0, duration: 0.8 }, 0.15)
      .from('[data-reveal]', { y: 10, autoAlpha: 0, duration: 0.5, stagger: 0.05, clearProps: 'all' }, 0.35)
    gsap.to('[data-hero]', { y: -8, duration: 4, ease: 'sine.inOut', repeat: -1, yoyo: true, delay: 1.2 })
  }), { scope: root })
  // The demo accounts arrive once the list has loaded.
  useGSAP(() => withMotion(() => {
    if (users.length) gsap.from('[data-demo]', { y: 8, autoAlpha: 0, duration: 0.4, ease: 'power2.out', stagger: 0.035, clearProps: 'all' })
  }), { scope: root, dependencies: [users.length] })

  async function signIn(u: string, p: string) {
    if (!u.trim() || !p) return setError(t.login.required)
    setBusy(u); setError('')
    try { onLogin(await api.login(u.trim(), p)) }
    catch (e) {
      const status = (e as { status?: number }).status
      setError(status === 429 ? t.rateLimited : status === 401 ? t.login.wrong : t.apiDown)
    } finally { setBusy(null) }
  }
  const submit = (e: FormEvent) => { e.preventDefault(); signIn(username, password) }
  const name = (u: DemoUser) => u.displayName.split(' · ')[lang === 'ar' ? 0 : 1] ?? u.displayName

  return (
    <div ref={root} className="ambient grid min-h-dvh lg:grid-cols-[1.05fr_1fr]">
      <section data-brand className="surface-brand relative m-3 hidden flex-col justify-between overflow-hidden p-10 lg:flex">
        <div className="flex items-center justify-between">
          <img src="/brand/cavt-logo-light.png" alt="CAVT · College of Advanced Vocational Training in Jordan" className="h-16 w-auto" />
          <LangToggle tone="dark" />
        </div>
        <img data-hero src="/brand/hero.png" alt="" aria-hidden="true"
          className="mx-auto my-6 w-full max-w-md rounded-[2rem] ring-1 ring-white/15 shadow-[0_30px_80px_-30px_rgb(0_0_0/0.5)]" />
        <div>
          <p data-brand-line className="mb-3 inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs ring-1 ring-white/20"><Sparkles className="h-3.5 w-3.5" aria-hidden="true" />{t.challenge}</p>
          <h1 data-brand-line className="max-w-md text-3xl font-semibold leading-tight">{t.appName}</h1>
          <p data-brand-line className="mt-2 max-w-md text-white/75">{t.tagline}</p>
        </div>
      </section>

      <section className="flex items-center justify-center p-4 sm:p-8">
        <div data-card className="w-full max-w-md">
          <div className="mb-6 flex items-center justify-between lg:hidden">
            <img src="/brand/cavt-mark.png" alt="CAVT" className="h-8 w-auto" />
            <LangToggle />
          </div>
          <div className="glass-strong rounded-[1.75rem] p-7">
            <p data-reveal className="eyebrow mb-1 flex items-center gap-1.5"><ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />{t.login.secure}</p>
            <h2 data-reveal className="text-2xl font-semibold tracking-tight">{t.login.title}</h2>
            <p data-reveal className="mb-5 text-sm text-stone-500 lg:hidden">{t.tagline}</p>
            {notice && <p data-reveal role="status" className="mb-4 mt-3 rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-800 ring-1 ring-amber-600/20">{notice}</p>}
            <form onSubmit={submit} className="mt-5 space-y-3" noValidate>
              <label data-reveal className="label">{t.login.username}
                <span className="relative">
                  <UserRound className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" aria-hidden="true" />
                  <input value={username} onChange={e => setUsername(e.target.value)} autoComplete="username" dir="ltr"
                    className="field ps-9 text-start" required maxLength={64} />
                </span>
              </label>
              <label data-reveal className="label">{t.login.password}
                <span className="relative">
                  <KeyRound className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" aria-hidden="true" />
                  <input type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" dir="ltr"
                    className="field ps-9 text-start" required maxLength={128} />
                </span>
              </label>
              {error && <p role="alert" className="text-sm text-brand-700">{error}</p>}
              <button data-reveal type="submit" disabled={!!busy} className="btn btn-primary w-full py-2.5">
                {busy && busy === username ? t.login.signingIn : t.login.submit}
                <ArrowRight className="h-4 w-4 rtl:rotate-180" aria-hidden="true" />
              </button>
            </form>
          </div>

          <div className="mt-6">
            <p data-reveal className="mb-2 text-center text-xs text-stone-500">{t.login.demo}</p>
            <div className="grid grid-cols-2 gap-2">
              {users.map(u => (
                <button key={u.username} data-demo onClick={() => { setUsername(u.username); setPassword('demo123'); signIn(u.username, 'demo123') }}
                  disabled={!!busy}
                  className="glass lift group flex items-center gap-2.5 rounded-2xl p-2.5 text-start text-sm">
                  <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-full text-xs font-semibold ${u.role === 'admin' ? 'bg-brand-600 text-white' : u.role === 'manager' ? 'bg-brand-100 text-brand-700' : 'bg-stone-100 text-stone-600'}`}>
                    {(u.displayName.split(' · ')[1] ?? u.username).slice(0, 1)}
                  </span>
                  <span className="min-w-0">
                    <span className="block truncate font-medium">{busy === u.username ? t.login.signingIn : name(u)}</span>
                    <span className="block truncate text-xs text-stone-500">{t.roles[u.role] ?? u.role}{u.department && ` · ${t.depts[u.department] ?? u.department}`}</span>
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>
    </div>
  )
}
