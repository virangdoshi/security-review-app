/** Browser: same-origin `/api/...` (Next rewrite). Server: INTERNAL_API_URL or NEXT_PUBLIC_API_URL. */
export function apiOrigin(): string {
  if (typeof window !== 'undefined') {
    return '';
  }
  return (
    process.env.INTERNAL_API_URL ||
    process.env.NEXT_PUBLIC_API_URL ||
    'http://localhost:8000'
  ).replace(/\/$/, '');
}

export function apiUrl(path: string): string {
  const normalized = path.startsWith('/') ? path : `/${path}`;
  const base = apiOrigin();
  return base ? `${base}${normalized}` : normalized;
}
