'use client'

import { ArrowRight, Eye, EyeOff, LockKeyhole, UserRound } from 'lucide-react'
import { useRouter } from 'next/navigation'
import { useRef, useState, type FormEvent, type ReactNode } from 'react'
import { workspace } from '@/components/workspace/i18n'
import { findAccount, login, type Account } from '@/lib/cavt-api'
import { setSession } from '@/lib/session'
import { cn } from '@/lib/utils'
import { useLang } from './hooks'

const ICON_STROKE = 1.5

function FieldLabel({ htmlFor, icon, children }: { htmlFor: string; icon: ReactNode; children: ReactNode }) {
  return (
    <label htmlFor={htmlFor} className="flex items-center gap-2 text-[13px] font-medium text-foreground/80">
      <span className="text-muted-foreground">{icon}</span>
      {children}
    </label>
  )
}

function PrimaryButton({ children, hidden, disabled }: { children: ReactNode; hidden?: boolean; disabled?: boolean }) {
  return (
    <button
      type="submit"
      disabled={disabled}
      tabIndex={hidden ? -1 : undefined}
      className="group flex h-12 w-full items-center justify-center gap-2 rounded-lg bg-primary text-[15px] font-semibold text-primary-foreground shadow-[0_10px_24px_-12px_rgba(165,29,53,0.6)] transition-[background-color,transform,box-shadow] duration-300 hover:bg-primary-hover hover:shadow-[0_14px_28px_-12px_rgba(125,23,43,0.6)] active:scale-[0.985] disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
    >
      {children}
      <ArrowRight
        className="size-4 transition-transform duration-300 group-hover:translate-x-0.5 rtl:rotate-180 rtl:group-hover:-translate-x-0.5"
        strokeWidth={ICON_STROKE + 0.25}
        aria-hidden="true"
      />
    </button>
  )
}

const inputBase =
  'h-12 w-full rounded-lg border bg-card px-4 text-[15px] text-foreground outline-none transition-[border-color,box-shadow] duration-300 placeholder:text-muted-foreground/70 focus:border-primary focus:ring-4 focus:ring-primary/10'

// One sign-in for everyone: the account's role decides which pages open (components/workspace/shell.tsx, PAGES).
export function LoginForm({ expired }: { expired?: boolean }) {
  const { t, lang, dir } = useLang()
  const app = workspace[lang]
  const router = useRouter()
  const [step, setStep] = useState<'username' | 'password'>('username')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState<'username' | 'unknown' | 'password' | null>(null)
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState('')
  const [account, setAccount] = useState<Account | null>(null)
  const usernameRef = useRef<HTMLInputElement>(null)
  const passwordRef = useRef<HTMLInputElement>(null)

  // Step one: the password box opens only for a username that exists.
  async function checkUsername() {
    setBusy(true)
    setFailure('')
    const found = await findAccount(username).catch(() => undefined)
    setBusy(false)
    if (found === undefined) return setFailure(app.offline)
    if (!found) {
      setError('unknown')
      usernameRef.current?.focus()
      return
    }
    setAccount(found)
    setStep('password')
    window.setTimeout(() => passwordRef.current?.focus({ preventScroll: true }), 320)
  }

  async function signIn(user: Account, secret: string) {
    setBusy(true)
    setFailure('')
    try {
      setSession(await login(user, secret))
      router.push('/workspace')
    } catch (e) {
      const status = (e as { status?: number }).status
      setFailure(status === 429 ? app.tooMany : status === 401 ? app.wrongLogin : status ? app.failed : app.offline)
      setBusy(false)
    }
  }

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (busy) return
    if (step === 'username') {
      if (!username.trim()) {
        setError('username')
        usernameRef.current?.focus()
        return
      }
      setError(null)
      void checkUsername()
      return
    }
    if (!password) {
      setError('password')
      passwordRef.current?.focus()
      return
    }
    setError(null)
    if (account) void signIn(account, password)
  }

  const editUsername = () => {
    setStep('username')
    setFailure('')
    setPassword('')
    setError(null)
    window.setTimeout(() => usernameRef.current?.focus(), 0)
  }

  const onPasswordStep = step === 'password'
  const badUsername = error === 'username' || error === 'unknown'

  return (
    <form onSubmit={onSubmit} noValidate aria-labelledby="signin-title" className="flex flex-col">
      <h2 id="signin-title" className="sr-only">
        {t.form.title}
      </h2>

      {expired && (
        <p role="status" className="mb-4 rounded-lg border border-border bg-ivory px-4 py-3 text-sm text-foreground">
          {app.expired}
        </p>
      )}

      <div className="flex flex-col gap-2">
        <FieldLabel htmlFor="username" icon={<UserRound className="size-3.5" strokeWidth={ICON_STROKE} aria-hidden="true" />}>
          {t.form.username}
        </FieldLabel>
        <div className="relative">
          <input
            ref={usernameRef}
            id="username"
            name="username"
            autoComplete="username"
            maxLength={64}
            // Usernames are Latin: typed left to right, but aligned with the page and clear of the Edit button.
            dir={username ? 'ltr' : undefined}
            style={{ textAlign: dir === 'rtl' ? 'right' : 'left', ...(onPasswordStep && { [dir === 'rtl' ? 'paddingLeft' : 'paddingRight']: '5rem' }) }}
            placeholder={t.form.usernamePh}
            value={username}
            readOnly={onPasswordStep}
            onChange={(e) => {
              setUsername(e.target.value)
              if (error) setError(null)
            }}
            aria-invalid={badUsername}
            aria-describedby={badUsername ? 'username-error' : undefined}
            className={cn(
              inputBase,
              badUsername ? 'border-primary' : 'border-input',
              onPasswordStep && 'bg-ivory text-foreground/80 focus:border-input focus:ring-0',
            )}
          />
          {onPasswordStep && (
            <button
              type="button"
              onClick={editUsername}
              aria-label={t.form.editLabel}
              className="absolute inset-y-0 end-1.5 my-auto h-8 rounded-md px-3 text-xs font-semibold text-primary transition-colors hover:bg-blush focus-visible:outline-2 focus-visible:outline-primary"
            >
              {t.form.edit}
            </button>
          )}
        </div>
        {badUsername && (
          <p id="username-error" role="alert" className="text-xs text-primary">
            {error === 'unknown' ? t.form.usernameUnknown : t.form.usernameError}
          </p>
        )}
      </div>

      <div className="collapse-y" data-open={!onPasswordStep} aria-hidden={onPasswordStep}>
        <div>
          <div className="pt-4">
            <PrimaryButton hidden={onPasswordStep} disabled={busy}>{busy && !onPasswordStep ? t.form.checking : t.form.continue}</PrimaryButton>
          </div>
        </div>
      </div>

      <div className="collapse-y" data-open={onPasswordStep} aria-hidden={!onPasswordStep}>
        <div>
          <div className="flex flex-col gap-2 pt-5">
            <FieldLabel htmlFor="password" icon={<LockKeyhole className="size-3.5" strokeWidth={ICON_STROKE} aria-hidden="true" />}>
              {t.form.password}
            </FieldLabel>
            <div className="relative">
              <input
                ref={passwordRef}
                id="password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                maxLength={128}
                placeholder={t.form.passwordPh}
                value={password}
                tabIndex={onPasswordStep ? undefined : -1}
                onChange={(e) => {
                  setPassword(e.target.value)
                  if (error === 'password') setError(null)
                }}
                aria-invalid={error === 'password'}
                aria-describedby={error === 'password' ? 'password-error' : undefined}
                className={cn(inputBase, 'pe-12', error === 'password' ? 'border-primary' : 'border-input')}
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                tabIndex={onPasswordStep ? undefined : -1}
                aria-label={showPassword ? t.form.hide : t.form.show}
                aria-pressed={showPassword}
                className={cn(
                  'absolute inset-y-0 end-1.5 my-auto grid size-9 place-items-center rounded-md transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-2 focus-visible:outline-primary',
                  showPassword ? 'text-primary' : 'text-muted-foreground',
                )}
              >
                {showPassword ? (
                  <EyeOff className="size-4" strokeWidth={ICON_STROKE} aria-hidden="true" />
                ) : (
                  <Eye className="size-4" strokeWidth={ICON_STROKE} aria-hidden="true" />
                )}
              </button>
            </div>
            {error === 'password' && (
              <p id="password-error" role="alert" className="text-xs text-primary">
                {t.form.passwordError}
              </p>
            )}
          </div>
          <div className="pt-4">
            <PrimaryButton hidden={!onPasswordStep} disabled={busy}>{busy ? t.form.signingIn : t.form.submit}</PrimaryButton>
          </div>
        </div>
      </div>

      <p role="alert" className="text-center text-sm text-primary">
        {failure && <span className="mt-4 block">{failure}</span>}
      </p>
    </form>
  )
}
