const BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8080'

export type Session = { token: string; username: string; displayName: string; role: string; department?: string }
export type Citation = { documentId: string; title: string; chunkId?: number; page?: number; snippet?: string; status?: string }
export type ChatResponse = { answer: string; citations: Citation[]; flags: string[]; proposedActionIds: number[] }
export type ChatTurn = { role: 'user' | 'assistant'; content: string }
export type PendingAction = {
  id: number; type: string; documentId?: string; payload: string; finalPayload?: string
  proposedBy: string; status: string; reviewer?: string; reviewNote?: string; createdAt: string
}

async function call<T>(path: string, token?: string, body?: unknown): Promise<T> {
  const res = await fetch(BASE + path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return res.json()
}

export const api = {
  demoUsers: () => call<{ username: string; displayName: string; role: string }[]>('/api/auth/demo-users'),
  login: (username: string, password: string) => call<Session>('/api/auth/login', undefined, { username, password }),
  chat: (s: Session, message: string, history: ChatTurn[]) => call<ChatResponse>('/api/chat', s.token, { message, history }),
  actions: (s: Session, status = 'pending') => call<PendingAction[]>(`/api/actions?status=${status}`, s.token),
  review: (s: Session, id: number, approve: boolean, note?: string, overridePayload?: unknown) =>
    call<PendingAction>(`/api/actions/${id}/${approve ? 'approve' : 'reject'}`, s.token, { note, overridePayload }),
}
