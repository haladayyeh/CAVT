/* Talks to the CAVT API through this app's own /backend proxy (next.config.mjs), so the CAVT project needs no change.
   When that API is not running, signing in opens a demo session instead: same pages, sample data from lib/demo.ts. */

/* The CAVT API's address, set when the page is built (Dockerfile). The browser calls it directly, so the API's sign-in
   limit counts each visitor. Without it (pnpm dev) calls go through /backend, and sample data steps in when the API is
   off; a build with an address holds no sample data at all. */
const API = process.env.NEXT_PUBLIC_CAVT_API ?? '/backend'
const sample = () => (process.env.NEXT_PUBLIC_CAVT_API ? null : import('./demo'))

export type Role = 'student' | 'employee' | 'manager' | 'admin'
export type Account = { username: string; displayName: string; role: Role; department?: string | null }
export type Session = Account & { token: string; demo?: boolean }

export type Doc = {
  id: string; title: string; source: string; department?: string; status: string; classificationLevel?: number | null
  versionLabel?: string; versionGroup?: string; docDate?: string; docType?: string; lang?: string; externalRef?: string
  correspondent?: string; direction?: string; replyStatus?: string; dueDate?: string; owner?: string; folderPath?: string
}
export type DocPage = { total: number; page: number; pageSize: number; rows: Doc[] }
export type DocDetail = {
  document: Doc
  versions: { id: string; title: string; status: string; versionLabel?: string; docDate?: string; current: boolean }[]
  chunks: { id: number; page?: number; text: string }[]
}
export type KeyCount = { key: string; count: number }
export type Facets = { sources: KeyCount[]; departments: KeyCount[]; statuses: KeyCount[]; levels: { key: number | null; count: number }[] }
export type Citation = { documentId: string; title: string; chunkId?: number; page?: number; snippet?: string; status?: string }
export type Answer = { answer: string; citations: Citation[]; flags: string[] }
export type Turn = { role: 'user' | 'assistant'; content: string }
export type Followup = { document: Doc; certainty: string; overdue: boolean; daysLeft?: number }
export type Filing = {
  title?: string; suggestedFolder?: string; department?: string | null; owner?: string; level?: number | null; tags?: string[]
  guideLine?: string; confidence?: number; needsOcr?: boolean
}
export type Action = {
  id: number; type: string; documentId?: string | null; payload: string; finalPayload?: string; proposedBy: string; status: string
  reviewer?: string; reviewNote?: string; createdAt: string; canReview: boolean
}
export type Rule = { id: string; folder: string; department?: string | null; owner: string; level?: number | null; tags: string[] }
export type Upload = { actionId: number; title: string; suggestion: Filing }
export type Partner = { name: string; aliases: string[]; documents: number; letters: number; minutes: number; awaitingReply: number; lastDate?: string }
export type Dashboard = {
  totals: { documents: number; diwan: number; folders: number; uploads: number; approved: number; drafts: number; superseded: number; unconfirmed: number }
  byDepartment: KeyCount[]
  followups: { total: number; confirmed: number; overdue: number }
  approvals: { toReview: number; mine: number }
  recentDocuments: Doc[]
  recentActivity: { at: string; username: string; action: string }[]
}
export type AuditEntry = { id: number; at: string; username: string; action: string; details?: string }
export type Metrics = { answers: number; p50Ms?: number; p95Ms?: number; maxMs?: number; users: number }
export type User = Account & { id: number; lastLogin?: string | null }
export type Users = { departments: string[]; roles: Role[]; users: User[] }
export type UserInput = { username?: string; displayName: string; role: Role; department?: string | null; password?: string }
export type System = {
  ai: { up: boolean; ms: number }; documents: number; unclassified: number; chunks: number; users: number; pendingActions: number
  last24h: { logins: number; failedLogins: number; questions: number }
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

let onExpired: () => void = () => {}
export const setExpiredHandler = (handler: () => void) => {
  onExpired = handler
}

async function call<T>(s: Session | null, path: string, body?: unknown, method = body === undefined ? 'GET' : 'POST'): Promise<T> {
  if (s?.demo) return (await sample())!.demoCall(s, method, path, body) as Promise<T>
  const form = body instanceof FormData
  const res = await fetch(API + path, {
    method,
    headers: { ...(form ? {} : { 'Content-Type': 'application/json' }), ...(s ? { Authorization: `Bearer ${s.token}` } : {}) },
    body: body === undefined ? undefined : form ? body : JSON.stringify(body),
  })
  if (res.status === 401 && s) onExpired()
  if (!res.ok) {
    const message = await res.json().then((j) => j?.error as string).catch(() => '')
    throw new ApiError(res.status, message || `${res.status} ${res.statusText}`)
  }
  return res.status === 204 ? (undefined as T) : res.json()
}

/* The proxy answers 500/502/504 when nothing listens behind it; the API itself always answers this route with 200. */
async function online(): Promise<Account[] | null> {
  try {
    const res = await fetch(`${API}/api/auth/demo-users`, { signal: AbortSignal.timeout(5000) })
    return res.ok ? await res.json() : null
  } catch {
    return null
  }
}

/* Each role signs in with its own kind of username: st-omar is a student, emp-sara an employee.
   The CAVT API stores the plain name (omar), so the prefix lives here only. */
export const PREFIX: Record<Role, string> = { student: 'st-', employee: 'emp-', manager: 'mgr-', admin: 'adm-' }
export const loginName = (u: { username: string; role: Role }) => PREFIX[u.role] + u.username

/* The account behind a typed username, or null when there is none. */
export async function findAccount(typed: string): Promise<Account | null> {
  const name = typed.trim().toLowerCase()
  const users = (await online()) ?? (await sample())?.demoAccounts()
  if (!users) throw new ApiError(503, 'offline')
  return users.find((u) => loginName(u) === name) ?? null
}

export async function login(user: Account, password: string): Promise<Session> {
  const demo = await sample()
  if (!demo || (await online())) return call<Session>(null, '/api/auth/login', { username: user.username, password })
  if (password !== demo.demoPassword(user.username)) throw new ApiError(401, 'wrong')
  const session: Session = { ...user, token: '', demo: true }
  await demo.demoCall(session, 'POST', '/api/auth/login', {})
  return session
}

const query = (params: Record<string, string | number | undefined>) =>
  new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== '').map(([k, v]) => [k, String(v)])).toString()

export const api = {
  logout: (s: Session) => call<void>(s, '/api/auth/logout', {}),
  ask: (s: Session, message: string, history: Turn[]) => call<Answer>(s, '/api/chat', { message, history }),
  document: (s: Session, id: string) => call<DocDetail>(s, `/api/documents/${id}`),
  documents: (s: Session, q: Record<string, string | number | undefined>) => call<DocPage>(s, `/api/documents?${query(q)}`),
  facets: (s: Session) => call<Facets>(s, '/api/documents/facets'),
  dashboard: (s: Session) => call<Dashboard>(s, '/api/dashboard'),
  followups: (s: Session) => call<Followup[]>(s, '/api/followups'),
  partners: (s: Session) => call<Partner[]>(s, '/api/partners'),
  partner: (s: Session, name: string) => call<{ name: string; documents: Doc[] }>(s, `/api/partners/trail?${query({ name })}`),
  upload: (s: Session, file: File, title: string) => {
    const form = new FormData()
    form.append('file', file)
    if (title.trim()) form.append('title', title.trim())
    return call<Upload>(s, '/api/filing/upload', form)
  },
  rules: (s: Session) => call<Rule[]>(s, '/api/filing/rules'),
  actions: (s: Session, status: 'pending' | 'all') => call<Action[]>(s, `/api/actions?status=${status}`),
  review: (s: Session, id: number, approve: boolean, note: string, change?: Filing) =>
    call<unknown>(s, `/api/actions/${id}/${approve ? 'approve' : 'reject'}`, { note: note || undefined, overridePayload: change }),
  audit: (s: Session) => call<AuditEntry[]>(s, '/api/audit?take=200'),
  metrics: (s: Session) => call<Metrics>(s, '/api/metrics'),
  users: (s: Session) => call<Users>(s, '/api/admin/users'),
  saveUser: (s: Session, input: UserInput, id?: number) =>
    call<User>(s, id === undefined ? '/api/admin/users' : `/api/admin/users/${id}`, input, id === undefined ? 'POST' : 'PUT'),
  system: (s: Session) => call<System>(s, '/api/admin/system'),
}
