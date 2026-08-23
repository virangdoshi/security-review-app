'use client'

import { Suspense, useState } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import PageShell from '@/components/PageShell'
import DocumentWorkflow from '@/components/DocumentWorkflow'
import { Document } from '@/types'

type DocumentMode = 'upload' | 'search' | 'fetch' | 'idle'

function DocumentsPageInner() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const [handoffError, setHandoffError] = useState<string | null>(null)

  const modeParam = searchParams.get('mode')
  const initialMode: DocumentMode =
    modeParam === 'upload' || modeParam === 'search' || modeParam === 'fetch' ? modeParam : 'idle'

  const redirectToAnalysis = (document: Document) => {
    if (!document.id || document.id === 'undefined' || document.id === 'null') {
      setHandoffError('Document was ready but no ID was returned. Please try again.')
      return
    }

    setHandoffError(null)
    const params = new URLSearchParams({ documentId: document.id })
    const auto = document.auto_analysis
    if (auto?.started && auto.analysis_id) {
      params.set('analysisId', auto.analysis_id)
    }
    router.push(`/analysis?${params.toString()}`)
  }

  return (
    <PageShell
      crumbs={[{ label: 'Reviews', href: '/reviews' }, { label: 'New review' }]}
      title="Start a review"
      description="Upload a file, search the knowledge base, or paste a document link. Analysis starts automatically."
    >
      <div className="panel">
        <div className="panel-header">
          <span>Add a document</span>
        </div>
        <div className="panel-body">
          {handoffError ? (
            <div className="mx-5 mt-4 px-3 py-2 rounded border border-[rgb(var(--bad)/0.3)] bg-[rgb(var(--bad)/0.1)]">
              <p className="text-xs text-[rgb(var(--bad))]">{handoffError}</p>
            </div>
          ) : null}
          <DocumentWorkflow
            inlineMode={true}
            initialMode={initialMode}
            onDocumentReady={redirectToAnalysis}
          />
        </div>
      </div>
    </PageShell>
  )
}

function DocumentsPageFallback() {
  return (
    <PageShell
      crumbs={[{ label: 'Reviews', href: '/reviews' }, { label: 'New review' }]}
      title="Start a review"
      description="Upload a file, search the knowledge base, or paste a document link. Analysis starts automatically."
    >
      <div className="panel">
        <div className="panel-header">
          <span>Add a document</span>
        </div>
        <div className="panel-body p-8 flex items-center justify-center gap-2 text-xs text-fg-muted">
          <div className="w-3.5 h-3.5 rounded-full border-2 border-border border-t-accent animate-spin" />
          Loading…
        </div>
      </div>
    </PageShell>
  )
}

export default function DocumentsPage() {
  return (
    <Suspense fallback={<DocumentsPageFallback />}>
      <DocumentsPageInner />
    </Suspense>
  )
}
