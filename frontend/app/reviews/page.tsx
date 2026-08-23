'use client'

import { useRouter } from 'next/navigation'
import PageShell from '@/components/PageShell'
import PreviousReviews from '@/components/PreviousReviews'

export default function ReviewsPage() {
  const router = useRouter()

  return (
    <PageShell
      crumbs={[{ label: 'Reviews', href: '/reviews' }, { label: 'History' }]}
      title="Review history"
      description="Browse past security reviews and their findings."
    >
      <PreviousReviews
        onAnalysisSelected={(analysis) =>
          router.push(`/managed-chat?analysis_id=${encodeURIComponent(analysis.analysis_id)}`)
        }
      />
    </PageShell>
  )
}
