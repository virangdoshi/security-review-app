/** Dev auth: obtain JWT via POST /api/auth/login when missing or stale.
 * Defaults to hardcoded admin/admin (matches backend BOOTSTRAP_DEFAULT_ADMIN).
 * Disable with NEXT_PUBLIC_AUTO_LOGIN=false.
 */

export function readBrowserAuthToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem('auth_token') || localStorage.getItem('access_token');
}

function isJwtExpiredOrInvalid(token: string): boolean {
  try {
    const parts = token.split('.');
    if (parts.length !== 3) return true;
    const b64 = parts[1].replace(/-/g, '+').replace(/_/g, '/');
    const padded = b64.padEnd(b64.length + ((4 - (b64.length % 4)) % 4), '=');
    const payload = JSON.parse(atob(padded)) as { exp?: number };
    if (typeof payload.exp !== 'number') return false;
    return Date.now() >= payload.exp * 1000 - 60_000;
  } catch {
    return true;
  }
}

function autoLoginEnabled(): boolean {
  const v = process.env.NEXT_PUBLIC_AUTO_LOGIN;
  if (v === 'false' || v === '0') return false;
  return true;
}

const DEV_LOGIN_EMAIL = process.env.NEXT_PUBLIC_DEV_LOGIN_EMAIL || 'admin';
const DEV_LOGIN_PASSWORD = process.env.NEXT_PUBLIC_DEV_LOGIN_PASSWORD || 'admin';

let inFlight: Promise<void> | null = null;

export async function ensureSessionAuth(): Promise<void> {
  if (typeof window === 'undefined') return;
  if (!autoLoginEnabled()) return;

  const token = readBrowserAuthToken();
  if (token && !isJwtExpiredOrInvalid(token)) return;

  if (inFlight) {
    await inFlight;
    return;
  }

  inFlight = (async () => {
    try {
      if (token) {
        localStorage.removeItem('auth_token');
        localStorage.removeItem('access_token');
      }
      const res = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: DEV_LOGIN_EMAIL,
          password: DEV_LOGIN_PASSWORD,
        }),
      });
      if (!res.ok) {
        console.warn('ensureSessionAuth: login failed', res.status);
        return;
      }
      const data = (await res.json()) as { access_token?: string };
      if (data.access_token) {
        localStorage.setItem('auth_token', data.access_token);
      }
    } catch (e) {
      console.warn('ensureSessionAuth: network error', e);
    } finally {
      inFlight = null;
    }
  })();

  return inFlight;
}
