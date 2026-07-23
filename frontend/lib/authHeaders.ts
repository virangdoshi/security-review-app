import { ensureSessionAuth, readBrowserAuthToken } from './sessionAuth';

/** JSON + optional Bearer from localStorage (`auth_token` or `access_token`). */
export function getAuthHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(extra || {}),
  };
  const token = readBrowserAuthToken();
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
}

/** Ensures mock session exists, then same as getAuthHeaders. */
export async function getAuthHeadersAsync(extra?: Record<string, string>): Promise<Record<string, string>> {
  await ensureSessionAuth();
  return getAuthHeaders(extra);
}
