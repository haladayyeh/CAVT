'use client'

import { Plus } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Reveal } from '@/components/cavt/reveal'
import { api, loginName, type Role, type Session, type User, type Users as Data } from '@/lib/cavt-api'
import { Button, Chip, Drawer, errorText, Field, Heading, inputClass, Note, PageTitle, personName, useLoad, useTexts } from './ui'

export function Users({ session }: { session: Session }) {
  const { w, lang } = useTexts()
  const { data, error, reload } = useLoad(() => api.users(session), 'users')
  const system = useLoad(() => api.system(session), 'system')
  const [form, setForm] = useState<{ user?: User } | null>(null)
  const [saved, setSaved] = useState(false)
  const s = system.data
  return (
    <>
      <PageTitle title={w.users.title} sub={w.users.sub} action={<Button onClick={() => { setSaved(false); setForm({}) }}><Plus className="size-4" aria-hidden="true" />{w.users.add}</Button>} />
      <Note error>{error}</Note>
      {!data && !error && <Note>{w.loading}</Note>}
      {saved && <Note>{w.users.saved}</Note>}
      <Reveal delay={150}>
        <ul className="border-t border-border">
          {data?.users.map((u) => (
            <li key={u.id} className="flex items-center gap-4 border-b border-border py-4">
              <span aria-hidden="true" className="grid size-10 shrink-0 place-items-center rounded-full bg-blush text-sm font-bold text-burgundy">{personName(u.displayName, 'en').slice(0, 1).toUpperCase()}</span>
              <span className="min-w-0 flex-1">
                <span className="block font-semibold text-foreground"><bdi>{personName(u.displayName, lang)}</bdi></span>
                <span className="block text-sm text-muted-foreground"><bdi>{loginName(u)}</bdi>{u.department && ` · ${w.depts[u.department] ?? u.department}`}</span>
              </span>
              <Chip tone={u.role === 'admin' ? 'strong' : u.role === 'manager' ? 'red' : 'plain'}>{w.roles[u.role]}</Chip>
              <Button kind="quiet" onClick={() => { setSaved(false); setForm({ user: u }) }}>{w.users.edit}</Button>
            </li>
          ))}
        </ul>
      </Reveal>
      <div className="mt-16 grid gap-14 lg:grid-cols-2 lg:gap-16">
        <Reveal>
          <Heading>{w.users.rules}</Heading>
          <ol className="mt-4 border-t border-border">
            {w.users.ruleList.map((r, i) => <li key={r} className="flex gap-4 border-b border-border py-3 text-[15px] text-foreground/85"><span className="text-xs leading-6 text-primary tabular-nums">{String(i + 1).padStart(2, '0')}</span>{r}</li>)}
          </ol>
        </Reveal>
        {s && (
          <Reveal delay={100}>
            <Heading>{w.users.ai}: <span className={s.ai.up ? 'text-foreground' : 'text-primary'}>{s.ai.up ? w.users.up : w.users.down}</span></Heading>
            <dl className="mt-4 border-t border-border">
              {([[s.documents, w.docs.found], [s.unclassified, w.users.unclassified], [s.pendingActions, w.approve.waiting]] as const).map(([n, l]) => (
                <div key={l} className="flex justify-between border-b border-border py-3 text-[15px]"><dt className="text-foreground/85">{l}</dt><dd className="font-semibold tabular-nums">{n}</dd></div>
              ))}
            </dl>
          </Reveal>
        )}
      </div>
      {form && data && <UserForm session={session} data={data} user={form.user} onClose={() => setForm(null)} onSaved={() => { setForm(null); setSaved(true); reload() }} />}
    </>
  )
}

function UserForm({ session, data, user, onClose, onSaved }: { session: Session; data: Data; user?: User; onClose: () => void; onSaved: () => void }) {
  const { w } = useTexts()
  const [username, setUsername] = useState('')
  const [displayName, setDisplayName] = useState(user?.displayName ?? '')
  const [role, setRole] = useState<Role>(user?.role ?? 'employee')
  const [department, setDepartment] = useState(user?.department ?? data.departments[0])
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const needsDepartment = role === 'employee' || role === 'manager'

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    try {
      await api.saveUser(session, { ...(user ? {} : { username: username.trim().toLowerCase() }), displayName: displayName.trim(), role, department: needsDepartment ? department : null, password: password || undefined }, user?.id)
      onSaved()
    } catch (err) {
      setError(errorText(err, w))
      setBusy(false)
    }
  }
  return (
    <Drawer title={user ? user.displayName : w.users.add} onClose={onClose}>
      <form onSubmit={submit} className="flex flex-col gap-5">
        {!user && <Field label={w.f.username}><input required dir="ltr" value={username} onChange={(e) => setUsername(e.target.value)} maxLength={32} pattern="[a-zA-Z][a-zA-Z0-9._\-]{1,31}" autoComplete="off" className={inputClass} /></Field>}
        <Field label={w.f.name}><input required dir="auto" value={displayName} onChange={(e) => setDisplayName(e.target.value)} maxLength={80} className={inputClass} /></Field>
        <Field label={w.f.role}>
          <select value={role} disabled={user?.username === session.username} onChange={(e) => setRole(e.target.value as Role)} className={inputClass}>{data.roles.map((r) => <option key={r} value={r}>{w.roles[r]}</option>)}</select>
        </Field>
        {needsDepartment && (
          <Field label={w.f.department}><select value={department} onChange={(e) => setDepartment(e.target.value)} className={inputClass}>{data.departments.map((d) => <option key={d} value={d}>{w.depts[d] ?? d}</option>)}</select></Field>
        )}
        <Field label={user ? w.users.newPassword : w.f.password}><input type="password" dir="ltr" required={!user} minLength={8} maxLength={128} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" className={inputClass} /></Field>
        {(user || username.trim()) && <p className="text-sm text-muted-foreground">{w.users.signsIn} <bdi className="font-semibold text-foreground">{loginName({ username: user?.username ?? username.trim().toLowerCase(), role })}</bdi></p>}
        {error && <p role="alert" className="text-sm text-primary">{error}</p>}
        <Button type="submit" disabled={busy} className="mt-2 h-12">{w.save}</Button>
      </form>
    </Drawer>
  )
}
