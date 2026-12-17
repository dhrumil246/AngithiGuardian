// Client for the backend HTTP API (backend/src/api.py). Every call carries the Cognito ID token.
import { idToken } from './auth'
import { config } from './config'
import type { House } from './types'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function call<T>(method: 'GET' | 'POST', path: string, body?: unknown): Promise<T> {
  const token = await idToken()
  if (!token) throw new ApiError(401, 'Signed out')
  const res = await fetch(`${config.apiUrl}${path}`, {
    method,
    headers: { Authorization: `Bearer ${token}`, ...(body ? { 'Content-Type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new ApiError(res.status, (data as { message?: string }).message ?? `The server answered ${res.status}`)
  return data as T
}

export const api = {
  house: () => call<House>('GET', '/house'),
  openVent: (roomId: string) => call('POST', `/rooms/${encodeURIComponent(roomId)}/vent`),
  acknowledge: (roomId: string) => call('POST', `/rooms/${encodeURIComponent(roomId)}/ack`),
  selfTest: (roomId: string) => call('POST', `/rooms/${encodeURIComponent(roomId)}/selftest`),
  presence: (home: boolean) => call<{ home: boolean }>('POST', '/me/presence', { home }),
}
