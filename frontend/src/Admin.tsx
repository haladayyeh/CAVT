import { Bot, Database, ShieldCheck, UserPlus, Users, type LucideIcon } from 'lucide-react'
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { api, type AdminUser, type AdminUsers, type Role, type Session, type SystemStatus, type UserInput } from './api'
import { useLang } from './i18n'
import { useReveal } from './motion'
import { useToast } from './overlay'
import { Card, ErrorText, PageHeader, SectionTitle, Skeleton } from './ui'

const needsDept = (role: Role) => role === 'manager' || role === 'employee'

// Administration (admin only; the API refuses everyone else): users, roles, departments and system health.
// Changing a user's role or department ends that user's open sessions at once (the API re-checks every token).
export function Admin({ session }: { session: Session }) {
  const { t } = useLang()
  const [data, setData] = useState<AdminUsers | null>(null)
  const [system, setSystem] = useState<SystemStatus | null>(null)
  const [editing, setEditing] = useState<number | 'new' | null>(null)
  const toast = useToast()
  const [error, setError] = useState('')
  const root = useRef<HTMLDivElement>(null)
  useReveal(root, [!!data, !!system])

  const load = useCallback(() => {
    api.adminUsers(session).then(setData).catch(e => setError(String(e.message ?? e)))
    api.system(session).then(setSystem).catch(() => {})
  }, [session])
  useEffect(load, [load])

  async function save(input: UserInput, id?: number) {
    setError('')
    try {
      if (id === undefined) await api.createUser(session, input); else await api.updateUser(session, id, input)
      toast(id === undefined ? t.ad.created : t.ad.saved)
      setEditing(null)
      load()
    } catch (e) { setError(String(e instanceof Error ? e.message : e)) }
  }

  const deptName = (d?: string | null) => d ? t.depts[d] ?? d : t.ad.none

  return (
    <div ref={root} className="space-y-4 pb-6">
      <PageHeader eyebrow={t.ad.eyebrow} title={t.tabAdmin} subtitle={t.ad.subtitle}
        actions={editing !== 'new' && <button onClick={() => setEditing('new')} className="btn btn-primary"><UserPlus className="h-4 w-4" aria-hidden="true" />{t.ad.add}</button>} />
      {!system && <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{[0, 1, 2, 3].map(i => <Skeleton key={i} className="h-28" />)}</div>}
      {system && (
        <div data-reveal className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat icon={Bot} label={t.ad.aiService} value={system.ai.up ? t.ad.up : t.ad.down} tone={system.ai.up ? 'ok' : 'bad'} sub={system.ai.up ? `${system.ai.ms} ms` : undefined} />
          <Stat icon={Database} label={t.ad.documents} value={system.documents} sub={`${system.unclassified} ${t.ad.unclassified}`} />
          <Stat icon={Database} label={t.ad.chunks} value={system.chunks} sub={`${system.embedded} ${t.ad.embedded}`} />
          <Stat icon={ShieldCheck} label={t.ad.pending} value={system.pendingActions}
            sub={`${system.last24h.logins} ${t.ad.logins} · ${system.last24h.failedLogins} ${t.ad.failed} · ${system.last24h.questions} ${t.ad.questions}`} />
        </div>
      )}

      <Card className="space-y-3">
        <div data-reveal><SectionTitle icon={Users}>{t.ad.users}</SectionTitle></div>
        <ErrorText error={error} />
        {editing === 'new' && data && <UserForm data={data} onSave={u => save(u)} onCancel={() => setEditing(null)} />}
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-start text-xs text-stone-500">
              <tr className="border-b">
                <th className="py-2.5 text-start font-medium">{t.ad.name}</th>
                <th className="text-start font-medium">{t.ad.username}</th>
                <th className="text-start font-medium">{t.ad.role}</th>
                <th className="text-start font-medium">{t.ad.department}</th>
                <th className="text-start font-medium">{t.ad.lastLogin}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {data?.users.map(u => editing === u.id ? (
                <tr key={u.id} className="border-b"><td colSpan={6} className="py-2">
                  <UserForm data={data} user={u} self={u.username === session.username} onSave={input => save(input, u.id)} onCancel={() => setEditing(null)} />
                </td></tr>
              ) : (
                <tr key={u.id} data-reveal className="border-b border-brand-800/[0.05] transition-colors last:border-0 hover:bg-white/60">
                  <td className="py-2.5">
                    <span className="flex items-center gap-2.5">
                      <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-full text-xs font-semibold ${u.role === 'admin' ? 'bg-brand-600 text-white' : u.role === 'manager' ? 'bg-brand-100 text-brand-700' : 'bg-stone-100 text-stone-600'}`}>{(u.displayName.split(' · ')[1] ?? u.username).slice(0, 1)}</span>
                      <bdi className="font-medium">{u.displayName}</bdi>
                    </span>
                  </td>
                  <td className="font-mono text-xs"><bdi>{u.username}</bdi></td>
                  <td><span className={`chip ${u.role === 'admin' ? 'bg-brand-600 text-white' : u.role === 'manager' ? 'bg-brand-100 text-brand-800' : 'bg-stone-100 text-stone-700'}`}>{t.roles[u.role] ?? u.role}</span></td>
                  <td>{deptName(u.department)}</td>
                  <td className="text-xs tabular-nums text-stone-500">{u.lastLogin ? new Date(u.lastLogin).toLocaleString('en-GB') : t.ad.never}</td>
                  <td className="text-end"><button onClick={() => setEditing(u.id)} className="btn btn-ghost btn-sm">{t.ad.edit}</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card className="space-y-2">
        <div data-reveal><SectionTitle icon={ShieldCheck}>{t.ad.rules}</SectionTitle></div>
        <ul data-reveal className="grid gap-2 text-sm text-stone-700 sm:grid-cols-2">
          {t.ad.ruleList.map((r, i) => <li key={r} className="flex gap-2 rounded-xl bg-white/60 px-3 py-2 ring-1 ring-brand-800/[0.05]"><span className="font-mono text-xs text-brand-600">{String(i + 1).padStart(2, '0')}</span>{r}</li>)}
        </ul>
      </Card>
    </div>
  )
}

function Stat({ icon: Icon, label, value, sub, tone }: { icon: LucideIcon; label: string; value: string | number; sub?: string; tone?: 'ok' | 'bad' }) {
  const color = tone === 'ok' ? 'text-emerald-700' : tone === 'bad' ? 'text-brand-600' : 'text-ink'
  return (
    <Card className="lift">
      <div className="mb-2 flex items-center justify-between">
        <Icon className="h-4 w-4 text-brand-600" aria-hidden="true" />
        {tone && <span className={`pulse-dot h-2 w-2 rounded-full ${tone === 'ok' ? 'bg-emerald-600 text-emerald-600/50' : 'bg-brand-600 text-brand-600/50'}`} />}
      </div>
      <div className="text-xs text-stone-500">{label}</div>
      <div className={`text-2xl font-semibold tabular-nums ${color}`}>{typeof value === 'number' ? value.toLocaleString('en-US') : value}</div>
      {sub && <div className="mt-0.5 text-xs text-stone-500">{sub}</div>}
    </Card>
  )
}

function UserForm({ data, user, self, onSave, onCancel }: {
  data: AdminUsers; user?: AdminUser; self?: boolean; onSave: (u: UserInput) => void; onCancel: () => void
}) {
  const { t } = useLang()
  const [username, setUsername] = useState(user?.username ?? '')
  const [displayName, setDisplayName] = useState(user?.displayName ?? '')
  const [role, setRole] = useState<Role>(user?.role ?? 'employee')
  const [department, setDepartment] = useState(user?.department ?? data.departments[0])
  const [password, setPassword] = useState('')

  const submit = (e: FormEvent) => {
    e.preventDefault()
    onSave({ username: user ? undefined : username, displayName, role, department: needsDept(role) ? department : null, password: password || undefined })
  }
  const field = 'field py-1.5'
  return (
    <form onSubmit={submit} className="grid gap-3 rounded-2xl bg-white/70 p-4 ring-1 ring-brand-800/[0.07] sm:grid-cols-2 lg:grid-cols-3">
      {!user && (
        <label className="label">{t.ad.username}
          <input value={username} onChange={e => setUsername(e.target.value)} dir="ltr" required maxLength={32} pattern="[a-zA-Z][a-zA-Z0-9._\-]{1,31}" className={field} />
        </label>
      )}
      <label className="label">{t.ad.name}
        <input value={displayName} onChange={e => setDisplayName(e.target.value)} dir="auto" required maxLength={80} className={field} />
      </label>
      <label className="label">{t.ad.role}
        <select value={role} onChange={e => setRole(e.target.value as Role)} disabled={self} className={field}>
          {data.roles.map(r => <option key={r} value={r}>{t.roles[r] ?? r}</option>)}
        </select>
      </label>
      <label className="label">{t.ad.department}
        {needsDept(role)
          ? <select value={department ?? ''} onChange={e => setDepartment(e.target.value)} className={field}>
              {data.departments.map(d => <option key={d} value={d}>{t.depts[d] ?? d}</option>)}
            </select>
          : <span className="py-2 text-stone-400">{t.ad.noDept}</span>}
      </label>
      <label className="label">{user ? t.ad.newPassword : t.ad.password}
        <input type="password" value={password} onChange={e => setPassword(e.target.value)} dir="ltr" autoComplete="new-password"
          required={!user} minLength={8} maxLength={128} className={field} />
      </label>
      <div className="flex items-end gap-2">
        <button type="submit" className="btn btn-primary">{user ? t.ad.save : t.ad.create}</button>
        <button type="button" onClick={onCancel} className="btn btn-ghost">{t.ad.cancel}</button>
      </div>
    </form>
  )
}
