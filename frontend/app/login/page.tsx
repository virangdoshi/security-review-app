'use client'

import { FormEvent, Suspense, useState } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { ApiError } from '@/lib/apiClient'
import { loginWithPassword } from '@/lib/sessionAuth'

function LoginForm() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const returnTo = searchParams.get('returnTo') || '/'

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    setLoading(true)
    try {
      await loginWithPassword(email.trim(), password)
      router.replace(returnTo.startsWith('/') ? returnTo : '/')
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : 'Login failed'
      setError(msg)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-bg flex items-center justify-center px-4">
      <div className="w-full max-w-md rounded-lg border border-border bg-bg-elevated p-8 shadow-sm">
        <h1 className="text-xl font-semibold text-fg">Sign in</h1>
        <p className="mt-1 text-sm text-fg-muted">
          Security Design Review Assistant
        </p>

        <form onSubmit={onSubmit} className="mt-6 space-y-4" data-testid="login-form">
          <div>
            <label htmlFor="email" className="block text-xs font-medium text-fg-muted mb-1">
              Email
            </label>
            <input
              id="email"
              data-testid="email-input"
              type="text"
              autoComplete="username"
              className="input w-full"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          <div>
            <label htmlFor="password" className="block text-xs font-medium text-fg-muted mb-1">
              Password
            </label>
            <input
              id="password"
              data-testid="password-input"
              type="password"
              autoComplete="current-password"
              className="input w-full"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          {error && (
            <p className="text-sm text-red-500" role="alert" data-testid="login-error">
              {error}
            </p>
          )}

          <button
            type="submit"
            data-testid="login-button"
            disabled={loading}
            className="btn btn-primary w-full disabled:opacity-60"
          >
            {loading ? 'Signing in…' : 'Sign in'}
          </button>
        </form>

        <p className="mt-4 text-xs text-fg-muted">
          Accounts are created by an administrator. Contact your admin if you need access.
        </p>
      </div>
    </div>
  )
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-bg flex items-center justify-center text-fg-muted text-sm">
          Loading…
        </div>
      }
    >
      <LoginForm />
    </Suspense>
  )
}
