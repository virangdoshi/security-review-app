'use client'

import { Suspense, useEffect, useState } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { ShieldCheckIcon } from '@heroicons/react/24/outline'
import PageShell from '@/components/PageShell'
import AnalysisResults from '@/components/AnalysisResults'
import { apiClient } from '@/lib/apiClient'
import { Analysis, Document } from '@/types'

function AnalysisPageInner() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const [currentDocument, setCurrentDocument] = useState<Document | null>(null)
  const [, setCurrentAnalysis] = useState<Analysis | null>(null)

  useEffect(() => {
    const documentId = searchParams.get('documentId')
    if (documentId && documentId !== 'undefined' && documentId !== 'null') {
      void fetchDocument(documentId)
    } else {
      setCurrentDocument(null)
    }
  }, [searchParams])

  const fetchDocument = async (documentId: string) => {
    try {
      const response = await apiClient(`/api/documents/${documentId}`)
      if (response.ok) setCurrentDocument(await response.json())
    } catch (error) {
      console.error('Error fetching document:', error)
    }
  }

  const handleAnalysisCompleted = (analysis: Analysis) => {
    setCurrentAnalysis(analysis)
    const id = analysis.analysis_id?.trim()
    if (id) {
      router.push(`/reviews/${id}`)
      return
    }
    router.push('/reviews')
  }

  return (
    <PageShell
      crumbs={[{ label: 'Reviews', href: '/reviews' }, { label: 'Analysis' }]}
      title={currentDocument?.filename || currentDocument?.title || 'Security analysis'}
      description={
        currentDocument
          ? 'Live threat model, findings, and security posture for this document.'
          : 'Select a document to start an analysis.'
      }
      showBack
      backHref="/documents"
    >
      {currentDocument ? (
        <AnalysisResults
          document={currentDocument}
          existingAnalysisId={searchParams.get('analysisId')}
          onAnalysisCompleted={handleAnalysisCompleted}
        />
      ) : (
        <div className="panel p-12 text-center">
          <div
            className="inline-flex items-center justify-center w-10 h-10 rounded-md mb-3"
            style={{ background: 'rgb(var(--accent) / 0.12)', color: 'rgb(var(--accent))' }}
          >
            <ShieldCheckIcon className="w-5 h-5" />
          </div>
          <h3 className="text-sm font-medium text-fg mb-1">No document selected</h3>
          <p className="text-xs text-fg-muted mb-4 max-w-sm mx-auto">
            Pick a document from your library or upload a new one to begin analysis.
          </p>
          <button onClick={() => router.push('/documents')} className="btn btn-primary mx-auto">
            Choose a document
          </button>
        </div>
      )}
    </PageShell>
  )
}

function AnalysisPageFallback() {
  return (
    <PageShell
      crumbs={[{ label: 'Reviews', href: '/reviews' }, { label: 'Analysis' }]}
      title="Security analysis"
      description="Loading…"
      showBack
      backHref="/documents"
    >
      <div className="panel p-8 flex items-center justify-center gap-2 text-xs text-fg-muted">
        <div className="w-3.5 h-3.5 rounded-full border-2 border-border border-t-accent animate-spin" />
        Loading…
      </div>
    </PageShell>
  )
}

export default function AnalysisPage() {
  return (
    <Suspense fallback={<AnalysisPageFallback />}>
      <AnalysisPageInner />
    </Suspense>
  )
}
