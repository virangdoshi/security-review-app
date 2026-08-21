'use client'

import { Suspense, useEffect, useState } from 'react'
import PageShell from '@/components/PageShell'
import SecurityAssistantChat from '@/components/SecurityAssistantChat'

export default function ManagedChatPage() {
  const [mounted, setMounted] = useState(false)
  useEffect(() => setMounted(true), [])
  if (!mounted) return null

  return (
    <PageShell
      crumbs={[{ label: 'Assistant' }]}
      title="AI assistant"
      description="Chat with the security assistant using your configured LLM provider."
    >
      <Suspense
        fallback={
          <div className="panel p-5 text-sm text-fg-muted">Loading assistant…</div>
        }
      >
        <SecurityAssistantChat />
      </Suspense>
    </PageShell>
  )
}
