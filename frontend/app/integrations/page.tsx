'use client'

import { useEffect, useState } from 'react'
import PageShell from '@/components/PageShell'
import KnowledgeIntegrations from '@/components/KnowledgeIntegrations'

export default function IntegrationsPage() {
  const [mounted, setMounted] = useState(false)
  useEffect(() => setMounted(true), [])
  if (!mounted) return null

  return (
    <PageShell
      crumbs={[{ label: 'Knowledge' }, { label: 'Integrations' }]}
      title="Integrations"
      description="Connect knowledge bases and data sources for security review context."
    >
      <div className="panel p-4 sm:p-6">
        <KnowledgeIntegrations />
      </div>
    </PageShell>
  )
}
