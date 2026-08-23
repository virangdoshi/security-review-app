'use client'

import PageShell from '@/components/PageShell'
import KnowledgeIntegrations from '@/components/KnowledgeIntegrations'

export default function IntegrationsPage() {
  return (
    <PageShell
      crumbs={[{ label: 'Knowledge', href: '/integrations' }, { label: 'Integrations' }]}
      title="Integrations"
      description="Connect knowledge bases and data sources for security review context."
    >
      <div className="panel p-4 sm:p-6">
        <KnowledgeIntegrations />
      </div>
    </PageShell>
  )
}
