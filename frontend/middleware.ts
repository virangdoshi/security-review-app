import { NextRequest, NextResponse } from 'next/server'

// The demo is a static, synthetic showcase. It does not request API data or
// expose a tenant's review content, so it can be shared without authentication.
const PUBLIC_PATHS = ['/login', '/demo']

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl

  // Let Next rewrites proxy /api to the backend — do not gate API traffic here.
  if (
    pathname.startsWith('/api') ||
    pathname.startsWith('/_next') ||
    pathname.startsWith('/favicon') ||
    pathname.includes('.')
  ) {
    return NextResponse.next()
  }

  if (PUBLIC_PATHS.some((p) => pathname === p || pathname.startsWith(`${p}/`))) {
    return NextResponse.next()
  }

  const token = request.cookies.get('access_token')?.value
  if (!token) {
    const loginUrl = request.nextUrl.clone()
    loginUrl.pathname = '/login'
    loginUrl.searchParams.set(
      'returnTo',
      pathname + (request.nextUrl.search || '')
    )
    return NextResponse.redirect(loginUrl)
  }

  return NextResponse.next()
}

export const config = {
  matcher: ['/((?!_next/static|_next/image|favicon.ico|api/).*)'],
}
