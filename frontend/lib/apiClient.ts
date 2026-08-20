/**
 * Central API client — same-origin /api via Next rewrite, cookie credentials.
 * Do not store JWTs in localStorage.
 */

import { apiUrl } from './apiBase'

export class ApiError extends Error {
  status: number
  body: unknown

  constructor(status: number, message: string, body?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.body = body
  }
}

function redirectToLogin(): void {
  if (typeof window === 'undefined') return
  const path = window.location.pathname + window.location.search
  if (path.startsWith('/login')) return
  const returnTo = encodeURIComponent(path || '/')
  window.location.href = `/login?returnTo=${returnTo}`
}

export type ApiClientOptions = RequestInit & {
  /** When true, 401 does not redirect (e.g. /api/auth/me on login page). */
  skipAuthRedirect?: boolean
}

export async function apiClient(
  path: string,
  options: ApiClientOptions = {}
): Promise<Response> {
  const { skipAuthRedirect, headers, ...rest } = options
  const url = path.startsWith('http') ? path : apiUrl(path)
  const res = await fetch(url, {
    ...rest,
    credentials: 'include',
    headers: {
      ...(rest.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(headers || {}),
    },
  })
  if (res.status === 401 && !skipAuthRedirect) {
    redirectToLogin()
  }
  return res
}

export async function apiJson<T = unknown>(
  path: string,
  options: ApiClientOptions = {}
): Promise<T> {
  const res = await apiClient(path, options)
  const body = await res.json().catch(() => ({}))
  if (!res.ok) {
    const detail =
      typeof body === 'object' && body && 'detail' in body
        ? String((body as { detail: unknown }).detail)
        : res.statusText
    throw new ApiError(res.status, detail || 'Request failed', body)
  }
  return body as T
}
