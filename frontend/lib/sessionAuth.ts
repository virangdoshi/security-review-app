/**
 * Session helpers for cookie-based JWT auth.
 * Auto-login is OFF by default; enable only with NEXT_PUBLIC_AUTO_LOGIN=true in development.
 */

import { apiClient, apiJson } from './apiClient'

export type SessionUser = {
  id: string
  email: string
  name: string
  role: string
  is_superuser?: boolean
}

export async function fetchCurrentUser(): Promise<SessionUser | null> {
  try {
    const res = await apiClient('/api/auth/me', { skipAuthRedirect: true })
    if (!res.ok) return null
    return (await res.json()) as SessionUser
  } catch {
    return null
  }
}

export async function loginWithPassword(
  email: string,
  password: string
): Promise<SessionUser> {
  const data = await apiJson<{ user: SessionUser }>('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
    skipAuthRedirect: true,
  })
  return data.user
}

export async function logoutSession(): Promise<void> {
  try {
    await apiClient('/api/auth/logout', { method: 'POST', skipAuthRedirect: true })
  } catch {
    // ignore
  }
}

function autoLoginEnabled(): boolean {
  if (process.env.NODE_ENV === 'production') return false
  const v = process.env.NEXT_PUBLIC_AUTO_LOGIN
  return v === 'true' || v === '1'
}

const DEV_LOGIN_EMAIL = process.env.NEXT_PUBLIC_DEV_LOGIN_EMAIL || 'admin'
const DEV_LOGIN_PASSWORD = process.env.NEXT_PUBLIC_DEV_LOGIN_PASSWORD || 'admin'

let inFlight: Promise<void> | null = null

/** Optional local-dev convenience — never runs in production builds. */
export async function ensureSessionAuth(): Promise<void> {
  if (typeof window === 'undefined') return
  if (!autoLoginEnabled()) return

  const me = await fetchCurrentUser()
  if (me) return

  if (inFlight) {
    await inFlight
    return
  }

  inFlight = (async () => {
    try {
      await loginWithPassword(DEV_LOGIN_EMAIL, DEV_LOGIN_PASSWORD)
    } catch (e) {
      console.warn('ensureSessionAuth: auto-login failed', e)
    } finally {
      inFlight = null
    }
  })()

  return inFlight
}

/** @deprecated Cookie auth — tokens are not readable from JS. */
export function readBrowserAuthToken(): string | null {
  return null
}
