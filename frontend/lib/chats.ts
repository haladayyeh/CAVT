import type { Answer } from './cavt-api'

/* A user's last five conversations, kept in this browser under their own username. */
export type Exchange = { question: string; answer?: Answer; error?: string; at?: string; old?: boolean; ms?: number }
export type Chat = { id: string; at: string; thread: Exchange[] }

const LIMIT = 5
const key = (username: string) => `cavt.chats.${username}`

export function readChats(username: string): Chat[] {
  try {
    const chats = JSON.parse(localStorage.getItem(key(username)) ?? '[]')
    return Array.isArray(chats) ? chats : []
  } catch {
    return []
  }
}

function write(username: string, chats: Chat[]) {
  try {
    if (chats.length) localStorage.setItem(key(username), JSON.stringify(chats))
    else localStorage.removeItem(key(username))
  } catch {
    /* Storage can be blocked or full: the conversation still works, it is just not kept. */
  }
  return chats
}

/* The newest first; the sixth is dropped. Only answered questions are kept. */
export function saveChat(username: string, id: string, thread: Exchange[]) {
  const kept = thread.filter((x) => x.answer).map(({ question, answer, at }) => ({ question, answer, at }))
  return write(username, [{ id, at: new Date().toISOString(), thread: kept }, ...readChats(username).filter((c) => c.id !== id)].slice(0, LIMIT))
}
export const removeChat = (username: string, id: string) => write(username, readChats(username).filter((c) => c.id !== id))
export const clearChats = (username: string) => write(username, [])
