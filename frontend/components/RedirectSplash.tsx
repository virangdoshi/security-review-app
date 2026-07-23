'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'

interface RedirectSplashProps {
  to: string
  /** Use `replace()` instead of `push()` so the stub doesn't pollute history. */
  replace?: boolean
  /** Shown to the user while the redirect resolves. */
  label?: string
}

export default function RedirectSplash({ to, replace = true, label = 'Redirecting…' }: RedirectSplashProps) {
  const router = useRouter()
  useEffect(() => {
    if (replace) router.replace(to)
    else router.push(to)
  }, [router, to, replace])

  return (
    <div className="min-h-screen bg-bg flex items-center justify-center">
      <div className="flex items-center gap-3 text-fg-muted text-sm">
        <div className="w-3 h-3 rounded-full border-2 border-border border-t-accent animate-spin" />
        {label}
      </div>
    </div>
  )
}
