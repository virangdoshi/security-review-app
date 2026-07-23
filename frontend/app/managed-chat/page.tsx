'use client'

import { useEffect, useState } from 'react'
import { ArrowTopRightOnSquareIcon, ChatBubbleLeftRightIcon } from '@heroicons/react/24/outline'
import PageShell from '@/components/PageShell'
import { STACK_AI_PROJECT_URL } from '@/components/StackAiEmbed'

export default function ManagedChatPage() {
  const [mounted, setMounted] = useState(false)
  useEffect(() => setMounted(true), [])
  if (!mounted) return null

  return (
    <PageShell
      crumbs={[{ label: 'Assistant' }]}
      title="AI assistant"
      description="Primary security assistant (StackAI)."
    >
      <div className="panel p-5">
        <div className="flex items-start gap-3 mb-4">
          <div
            className="w-8 h-8 rounded-md flex items-center justify-center flex-shrink-0"
            style={{ background: 'rgb(var(--accent) / 0.15)', color: 'rgb(var(--accent))' }}
          >
            <ChatBubbleLeftRightIcon className="w-4 h-4" />
          </div>
          <div className="space-y-2">
            <p className="text-sm text-fg">
              The AI assistant is the <strong>floating chat</strong> pinned to the{' '}
              <strong>bottom-right</strong> of every page. Click it to open or collapse the StackAI
              panel.
            </p>
            <p className="text-xs text-fg-muted">
              If it doesn&apos;t appear or fails to load, open the same project in a new tab.
            </p>
          </div>
        </div>
        <a
          href={STACK_AI_PROJECT_URL}
          target="_blank"
          rel="noopener noreferrer"
          className="btn btn-primary"
        >
          Open in new tab
          <ArrowTopRightOnSquareIcon className="w-3.5 h-3.5" />
        </a>
      </div>
    </PageShell>
  )
}
