const BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8080'

export type Role = 'admin' | 'manager' | 'employee' | 'student'
export type Session = { token: string; username: string; displayName: string; role: Role; department?: string }
export type DemoUser = { username: string; displayName: string; role: Role; department?: string }
export type Citation = { documentId: string; title: string; chunkId?: number; page?: number; snippet?: string; status?: string }
export type ChatResponse = { answer: string; citations: Citation[]; flags: string[]; proposedActionIds: number[] }
export type ChatTurn = { role: 'user' | 'assistant'; content: string }

export type Doc = {
  id: string; source: string; externalRef?: string; title: string; lang?: string; department?: string
  folderPath?: string; docType?: string; status: string; versionGroup?: string; versionLabel?: string
  supersedesId?: string; docDate?: string; classificationLevel?: number | null; classification: string
  owner?: string; tags: string[]; uploadedBy?: string; correspondent?: string; direction?: string
  replyStatus?: string; dueDate?: string; ocrConfidence?: number | null
}
export type DocVersion = { id: string; title: string; status: string; versionLabel?: string; docDate?: string; current: boolean }
export type DocDetail = { document: Doc; versions: DocVersion[]; chunks: { id: number; page?: number; text: string; ocrConfidence?: number }[] }

export type Followup = {
  document: Doc; certainty: 'confirmed_pending' | 'uncertain_status'; lowOcr: boolean; overdue: boolean; daysLeft?: number
}

export type FilingPayload = {
  title?: string; currentFolder?: string; suggestedFolder?: string; department?: string | null; owner?: string
  level?: number | null; tags?: string[]; reason?: string; guideLine?: string; guide?: string; confidence?: number; matchedKeywords?: string[]
  alternatives?: { ruleId: string; folder: string; department?: string; score: number }[]; needsOcr?: boolean
}
export type PendingAction = {
  id: number; type: string; documentId?: string; payload: string; finalPayload?: string; proposedBy: string
  status: string; reviewer?: string; reviewNote?: string; createdAt: string; reviewedAt?: string; canReview: boolean
}
export type FilingRule = { id: string; folder: string; department?: string; owner: string; level?: number; tags: string[]; guideLine: string }
export type UploadResult = { documentId: string; title: string; chunks: number; needsOcr: boolean; actionId: number; suggestion: FilingPayload }
export type AuditEntry = { id: number; at: string; username: string; action: string; details?: string }
export type Metrics = { answers: number; p50Ms?: number; p95Ms?: number; maxMs?: number; users: number; since?: string }

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) { super(message); this.status = status }
}

export type DocRow = {
  id: string; title: string; source: string; department?: string; status: string; classificationLevel?: number | null
  versionLabel?: string; docDate?: string; docType?: string; lang?: string; externalRef?: string; correspondent?: string
  ocrConfidence?: number | null; hasVersions: boolean
}
export type DocPage = { total: number; page: number; pageSize: number; rows: DocRow[] }
export type KeyCount = { key: string; count: number }
export type Facets = { sources: KeyCount[]; departments: KeyCount[]; statuses: KeyCount[]; docTypes: KeyCount[]; languages: KeyCount[]; levels: { key: number | null; count: number }[] }
export type Dashboard = {
  totals: { documents: number; diwan: number; folders: number; uploads: number; approved: number; drafts: number; superseded: number; unconfirmed: number; lowOcr: number }
  byDepartment: KeyCount[]
  followups: { total: number; confirmed: number; overdue: number }
  approvals: { toReview: number; mine: number }
  recentDocuments: { id: string; title: string; source: string; department?: string; status: string; docDate?: string; versionLabel?: string }[]
  recentActivity: { at: string; username: string; action: string }[]
}
export type DocQuery = { q?: string; source?: string; department?: string; status?: string; level?: string; docType?: string; lang?: string; sort?: string; page?: number; pageSize?: number }

export type Partner = { name: string; aliases: string[]; documents: number; letters: number; minutes: number; awaitingReply: number; lastDate?: string }
export type PartnerDoc = {
  id: string; title: string; source: string; docType?: string; direction?: string; replyStatus?: string; status: string; docDate?: string
  dueDate?: string; externalRef?: string; department?: string; classificationLevel?: number | null; versionLabel?: string; lang?: string
  ocrConfidence?: number | null; excerpt?: string
}
export type PartnerTrail = { name: string; aliases: string[]; documents: PartnerDoc[] }
export type AdminUser = { id: number; username: string; displayName: string; role: Role; department?: string | null; lastLogin?: string | null }
export type AdminUsers = { departments: string[]; roles: Role[]; users: AdminUser[] }
export type UserInput = { username?: string; displayName: string; role: Role; department?: string | null; password?: string }
export type SystemStatus = {
  ai: { up: boolean; ms: number }; documents: number; unclassified: number; chunks: number; embedded: number; users: number; pendingActions: number
  last24h: { logins: number; failedLogins: number; questions: number }
}

// Called when the API answers 401 to a signed-in request (token expired or revoked): the app returns to login.
let onUnauthorized: () => void = () => {}
export const setUnauthorizedHandler = (f: () => void) => { onUnauthorized = f }

// Seconds left before a JWT expires (from its "exp" claim); the server still checks the signature and expiry itself.
export function tokenSecondsLeft(token: string): number {
  try {
    const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
    return payload.exp - Date.now() / 1000
  } catch { return 0 }
}

async function call<T>(path: string, token?: string, body?: unknown, form?: FormData, method?: string): Promise<T & { _ms?: number }> {
  const res = await fetch(BASE + path, {
    method: method ?? (body === undefined && !form ? 'GET' : 'POST'),
    headers: {
      ...(form ? {} : { 'Content-Type': 'application/json' }),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: form ?? (body === undefined ? undefined : JSON.stringify(body)),
  })
  if (res.status === 401 && token) onUnauthorized()
  if (res.status === 429) throw new ApiError(429, 'rate_limited')
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`
    try { const j = await res.json(); if (j?.error) msg = j.error } catch { /* empty body */ }
    throw new ApiError(res.status, msg)
  }
  if (res.status === 204) return undefined as unknown as T & { _ms?: number }
  const data = await res.json()
  const ms = res.headers.get('X-Response-Time-Ms')
  if (ms && data && typeof data === 'object' && !Array.isArray(data)) data._ms = Number(ms)
  return data
}

export const api = {
  demoUsers: () => call<DemoUser[]>('/api/auth/demo-users'),
  login: (username: string, password: string) => call<Session>('/api/auth/login', undefined, { username, password }),
  logout: (s: Session) => call<void>('/api/auth/logout', s.token, {}),
  dashboard: (s: Session) => call<Dashboard>('/api/dashboard', s.token),
  documents: (s: Session, q: DocQuery) => {
    const p = new URLSearchParams()
    Object.entries(q).forEach(([k, v]) => { if (v !== undefined && v !== '') p.set(k, String(v)) })
    return call<DocPage>(`/api/documents?${p}`, s.token)
  },
  facets: (s: Session) => call<Facets>('/api/documents/facets', s.token),
  chat: (s: Session, message: string, history: ChatTurn[]) => call<ChatResponse>('/api/chat', s.token, { message, history }),
  document: (s: Session, id: string) => call<DocDetail>(`/api/documents/${id}`, s.token),
  followups: (s: Session) => call<Followup[]>('/api/followups', s.token),
  actions: (s: Session, status = 'pending') => call<PendingAction[]>(`/api/actions?status=${status}`, s.token),
  review: (s: Session, id: number, approve: boolean, note?: string, overridePayload?: unknown) =>
    call<PendingAction>(`/api/actions/${id}/${approve ? 'approve' : 'reject'}`, s.token, { note, overridePayload }),
  upload: (s: Session, file: File, title?: string) => {
    const f = new FormData()
    f.append('file', file)
    if (title) f.append('title', title)
    return call<UploadResult>('/api/filing/upload', s.token, undefined, f)
  },
  unclassified: (s: Session) =>
    call<{ id: string; title: string; source: string; folderPath?: string; uploadedBy?: string; hasPendingProposal: boolean }[]>('/api/filing/unclassified', s.token),
  suggest: (s: Session, id: string) => call<{ actionId: number; suggestion: FilingPayload }>(`/api/filing/${id}/suggest`, s.token, {}),
  rules: (s: Session) => call<FilingRule[]>('/api/filing/rules', s.token),
  audit: (s: Session, user?: string, action?: string) =>
    call<AuditEntry[]>(`/api/audit?take=200${user ? `&user=${encodeURIComponent(user)}` : ''}${action ? `&action=${encodeURIComponent(action)}` : ''}`, s.token),
  metrics: (s: Session) => call<Metrics>('/api/metrics', s.token),
  partners: (s: Session) => call<Partner[]>('/api/partners', s.token),
  partnerTrail: (s: Session, name: string) => call<PartnerTrail>(`/api/partners/trail?name=${encodeURIComponent(name)}`, s.token),
  adminUsers: (s: Session) => call<AdminUsers>('/api/admin/users', s.token),
  createUser: (s: Session, u: UserInput) => call<AdminUser>('/api/admin/users', s.token, u),
  updateUser: (s: Session, id: number, u: UserInput) => call<AdminUser>(`/api/admin/users/${id}`, s.token, u, undefined, 'PUT'),
  system: (s: Session) => call<SystemStatus>('/api/admin/system', s.token),
}
