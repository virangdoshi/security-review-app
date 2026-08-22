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
      <div
        className="flex items-start gap-3 rounded-md border border-[rgb(var(--warn)/0.35)] bg-[rgb(var(--warn)/0.1)] px-4 py-3"
        role="status"
        data-testid="chat-coming-soon"
      >
        <span className="badge badge-warn flex-shrink-0">Coming soon</span>
        <p className="text-sm text-fg">
          The in-app security assistant is under construction. You can preview the UI below; messaging
          will be enabled when this feature ships.
        </p>
      </div>

      <div className="pointer-events-none opacity-60 select-none" aria-disabled="true">
        <Suspense
          fallback={
            <div className="panel p-5 text-sm text-fg-muted">Loading assistant…</div>
          }
        >
          <SecurityAssistantChat />
        </Suspense>
      </div>
    </PageShell>
  )
}
