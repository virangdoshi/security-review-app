'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'

/** Redirect /app to single document-ingestion page (wizard entry). */
export default function AppRedirectPage() {
  const router = useRouter()
  useEffect(() => {
    router.replace('/documents')
  }, [router])
  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 flex items-center justify-center">
      <div className="text-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600 mx-auto mb-4" />
        <p className="text-gray-600 dark:text-gray-400">Redirecting to Documents...</p>
      </div>
    </div>
  )
}
