'use client'

import PageShell from '@/components/PageShell'
import MetricsDashboard from '@/components/MetricsDashboard'

export default function MetricsPage() {
  return (
    <PageShell
      crumbs={[{ label: 'Overview', href: '/' }, { label: 'Metrics' }]}
      title="Metrics & trends"
      description="Analysis performance, coverage, and system throughput."
    >
      <MetricsDashboard />
    </PageShell>
  )
}
