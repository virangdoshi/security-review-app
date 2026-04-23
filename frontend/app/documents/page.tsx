'use client'

import { useEffect, useState } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import PageShell from '@/components/PageShell'
import IntegrationsDocumentSelector from '@/components/IntegrationsDocumentSelector'
import DocumentWorkflow from '@/components/DocumentWorkflow'
import { Document } from '@/types'

type DocumentMode = 'upload' | 'search' | 'fetch' | 'idle'

export default function DocumentsPage() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const [mounted, setMounted] = useState(false)

  const modeParam = searchParams.get('mode')
  const initialMode: DocumentMode =
    modeParam === 'upload' || modeParam === 'search' || modeParam === 'fetch' ? modeParam : 'idle'

  useEffect(() => setMounted(true), [])

  const redirectToAnalysis = (document: Document) => {
    if (document.id) {
      const params = new URLSearchParams({ documentId: document.id })
      const auto = document.auto_analysis
      if (auto?.started && auto.analysis_id) {
        params.set('analysisId', auto.analysis_id)
      }
      router.push(`/analysis?${params.toString()}`)
    } else {
      const fetchDocumentId = async () => {
        try {
          const response = await fetch(
            `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/documents/documents?limit=10`
          )
          if (response.ok) {
            const documents = await response.json()
            const matchingDoc = documents.find(
              (doc: Document) =>
                doc.filename === document.filename || doc.title === document.title
            )
            if (matchingDoc?.id) {
              router.push(`/analysis?documentId=${matchingDoc.id}`)
              return
            }
          }
        } catch (error) {
          console.warn('Failed to fetch document ID:', error)
        }
        console.warn('Document ID not found, please select the document again')
      }
      fetchDocumentId()
    }
  }

  const handleDocumentSelected = (document: Document) => {
    redirectToAnalysis(document)
  }

  if (!mounted) return null

  return (
    <PageShell
      crumbs={[{ label: 'Reviews' }, { label: 'New review' }]}
      title="Start a review"
      description="Add a document (upload, search, or fetch) or pick one from your existing collection."
    >
      <div className="panel">
        <div className="panel-header">
          <span>Add a document</span>
        </div>
        <div className="panel-body">
          <DocumentWorkflow
            inlineMode={true}
            initialMode={initialMode}
            onDocumentReady={redirectToAnalysis}
          />
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <span>Browse existing documents</span>
        </div>
        <div className="panel-body">
          <IntegrationsDocumentSelector onDocumentSelected={handleDocumentSelected} />
        </div>
      </div>
    </PageShell>
  )
}
