'use client'

import { useParams, useRouter } from 'next/navigation'
import { useEffect } from 'react'

/** Redirect /review/[id] to /reviews/[id] for backward compatibility. */
export default function ReviewIdRedirect() {
  const params = useParams()
  const router = useRouter()

  useEffect(() => {
    if (params.id) {
      router.replace(`/reviews/${params.id}`)
    } else {
      router.replace('/reviews')
    }
  }, [params.id, router])

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 flex items-center justify-center">
      <div className="text-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600 mx-auto mb-4" />
        <p className="text-gray-600 dark:text-gray-400">Redirecting to review...</p>
      </div>
    </div>
  )
}
