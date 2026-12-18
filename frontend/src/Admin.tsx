import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { api, type AdminUser, type AdminUsers, type Role, type Session, type SystemStatus, type UserInput } from './api'
import { useLang } from './i18n'
import { useReveal } from './motion'
import { Card, ErrorText } from './ui'

const needsDept = (role: Role) => role === 'manager' || role === 'employee'

// Administration (admin only; the API refuses everyone else): users, roles, departments and system health.
// Changing a user's role or department ends that user's open sessions at once (the API re-checks every token).
export function Admin({ session }: { session: Session }) {
  const { t } = useLang()
  const [data, setData] = useState<AdminUsers | null>(null)
  const [system, setSystem] = useState<SystemStatus | null>(null)
  const [editing, setEditing] = useState<number | 'new' | null>(null)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const root = useRef<HTMLDivElement>(null)
  useReveal(root, [!!data, !!system])

  const load = useCallback(() => {
    api.adminUsers(session).then(setData).catch(e => setError(String(e.message ?? e)))
    api.system(session).then(setSystem).catch(() => {})
  }, [session])
  useEffect(load, [load])

  async function save(input: UserInput, id?: number) {
    setError(''); setMessage('')
    try {
      if (id === undefined) await api.createUser(session, input); else await api.updateUser(session, id, input)
      setMessage(id === undefined ? t.ad.created : t.ad.saved)
      setEditing(null)
      load()
    } catch (e) { setError(String(e instanceof Error ? e.message : e)) }
  }

  const deptName = (d?: string | null) => d ? t.depts[d] ?? d : t.ad.none

  return (
    <div ref={root} className="min-h-0 flex-1 space-y-4 overflow-y-auto">
      {system && (
        <div data-reveal className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat label={t.ad.aiService} value={system.ai.up ? t.ad.up : t.ad.down} tone={system.ai.up ? 'ok' : 'bad'} sub={system.ai.up ? `${system.ai.ms} ms` : undefined} />
          <Stat label={t.ad.documents} value={system.documents} sub={`${system.unclassified} ${t.ad.unclassified}`} />
          <Stat label={t.ad.chunks} value={system.chunks} sub={`${system.embedded} ${t.ad.embedded}`} />
          <Stat label={t.ad.pending} value={system.pendingActions}
            sub={`${system.last24h.logins} ${t.ad.logins} · ${system.last24h.failedLogins} ${t.ad.failed} · ${system.last24h.questions} ${t.ad.questions}`} />
        </div>
      )}

      <Card className="space-y-3" >
        <div data-reveal className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-semibold">{t.ad.users}</h2>
          {editing !== 'new' && <button onClick={() => { setEditing('new'); setMessage('') }} className="rounded-lg bg-slate-900 px-3 py-1.5 text-sm text-white hover:bg-slate-700">{t.ad.add}</button>}
        </div>
        {message && <p role="status" className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{message}</p>}
        <ErrorText error={error} />
        {editing === 'new' && data && <UserForm data={data} onSave={u => save(u)} onCancel={() => setEditing(null)} />}
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-start text-xs text-slate-500">
              <tr className="border-b">
                <th className="py-2 text-start font-medium">{t.ad.name}</th>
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
                <tr key={u.id} data-reveal className="border-b last:border-0">
                  <td className="py-2"><bdi>{u.displayName}</bdi></td>
                  <td className="font-mono text-xs"><bdi>{u.username}</bdi></td>
                  <td><span className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">{t.roles[u.role] ?? u.role}</span></td>
                  <td>{deptName(u.department)}</td>
                  <td className="text-xs tabular-nums text-slate-500">{u.lastLogin ? new Date(u.lastLogin).toLocaleString('en-GB') : t.ad.never}</td>
                  <td className="text-end"><button onClick={() => { setEditing(u.id); setMessage('') }} className="rounded border px-2 py-0.5 text-xs hover:bg-slate-100">{t.ad.edit}</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card className="space-y-2">
        <h2 data-reveal className="font-semibold">{t.ad.rules}</h2>
        <ul data-reveal className="list-disc space-y-1 ps-5 text-sm text-slate-600">
          {t.ad.ruleList.map(r => <li key={r}>{r}</li>)}
        </ul>
      </Card>
    </div>
  )
}

function Stat({ label, value, sub, tone }: { label: string; value: string | number; sub?: string; tone?: 'ok' | 'bad' }) {
  const color = tone === 'ok' ? 'text-emerald-700' : tone === 'bad' ? 'text-red-600' : 'text-slate-900'
  return (
    <Card>
      <div className="text-xs text-slate-500">{label}</div>
      <div className={`text-2xl font-semibold tabular-nums ${color}`}>{typeof value === 'number' ? value.toLocaleString('en-US') : value}</div>
      {sub && <div className="mt-0.5 text-xs text-slate-500">{sub}</div>}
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
  const field = 'rounded-lg border px-2 py-1.5 text-sm'
  return (
    <form onSubmit={submit} className="grid gap-2 rounded-lg bg-slate-50 p-3 sm:grid-cols-2 lg:grid-cols-3">
      {!user && (
        <label className="grid gap-1 text-xs">{t.ad.username}
          <input value={username} onChange={e => setUsername(e.target.value)} dir="ltr" required maxLength={32} pattern="[a-zA-Z][a-zA-Z0-9._\-]{1,31}" className={field} />
        </label>
      )}
      <label className="grid gap-1 text-xs">{t.ad.name}
        <input value={displayName} onChange={e => setDisplayName(e.target.value)} dir="auto" required maxLength={80} className={field} />
      </label>
      <label className="grid gap-1 text-xs">{t.ad.role}
        <select value={role} onChange={e => setRole(e.target.value as Role)} disabled={self} className={field}>
          {data.roles.map(r => <option key={r} value={r}>{t.roles[r] ?? r}</option>)}
        </select>
      </label>
      <label className="grid gap-1 text-xs">{t.ad.department}
        {needsDept(role)
          ? <select value={department ?? ''} onChange={e => setDepartment(e.target.value)} className={field}>
              {data.departments.map(d => <option key={d} value={d}>{t.depts[d] ?? d}</option>)}
            </select>
          : <span className="py-1.5 text-slate-400">{t.ad.noDept}</span>}
      </label>
      <label className="grid gap-1 text-xs">{user ? t.ad.newPassword : t.ad.password}
        <input type="password" value={password} onChange={e => setPassword(e.target.value)} dir="ltr" autoComplete="new-password"
          required={!user} minLength={8} maxLength={128} className={field} />
      </label>
      <div className="flex items-end gap-2">
        <button type="submit" className="rounded-lg bg-slate-900 px-3 py-1.5 text-sm text-white hover:bg-slate-700">{user ? t.ad.save : t.ad.create}</button>
        <button type="button" onClick={onCancel} className="rounded-lg border px-3 py-1.5 text-sm hover:bg-slate-100">{t.ad.cancel}</button>
      </div>
    </form>
  )
}
