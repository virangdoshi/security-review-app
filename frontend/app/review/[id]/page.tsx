'use client'

import { useEffect } from 'react'
import { useParams, useRouter } from 'next/navigation'

/** Redirect /review/[id] → /reviews/[id] for backward compatibility. */
export default function ReviewIdRedirect() {
  const params = useParams()
  const router = useRouter()

  useEffect(() => {
    if (params?.id) router.replace(`/reviews/${params.id}`)
    else router.replace('/reviews')
  }, [params, router])

  return (
    <div className="min-h-screen bg-bg flex items-center justify-center">
      <div className="flex items-center gap-3 text-fg-muted text-sm">
        <div className="w-3 h-3 rounded-full border-2 border-border border-t-accent animate-spin" />
        Redirecting to review…
      </div>
    </div>
  )
}
