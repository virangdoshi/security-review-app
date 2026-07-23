'use client'

import { useEffect, useState } from 'react'
import PageShell from '@/components/PageShell'
import MetricsDashboard from '@/components/MetricsDashboard'

export default function MetricsPage() {
  const [mounted, setMounted] = useState(false)
  useEffect(() => setMounted(true), [])
  if (!mounted) return null

  return (
    <PageShell
      crumbs={[{ label: 'Overview' }, { label: 'Metrics' }]}
      title="Metrics & trends"
      description="Analysis performance, coverage, and system throughput."
    >
      <MetricsDashboard />
    </PageShell>
  )
}
