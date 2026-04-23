'use client'

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import {
  ArrowPathIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  PlayCircleIcon,
  XMarkIcon,
  MagnifyingGlassIcon,
} from '@heroicons/react/24/outline'
import PageShell from '@/components/PageShell'
import type { IndexedDocumentRow, IndexedDocumentsListResponse } from '@/types'

interface AnalyzeAcceptedResponse {
  analysis_id: string
  status?: string
}

const PAGE_SIZE = 50

const DOCUMENT_TYPE_LABELS: Record<string, string> = {
  pdf: 'PDF',
  markdown: 'Markdown',
  md: 'Markdown',
  text: 'Plain text',
  txt: 'Plain text',
  document: 'Document',
  unknown: 'Other',
  external_url: 'Web link',
  confluence: 'Confluence',
  confluence_page: 'Confluence',
  google_doc: 'Google Doc',
  indexed: 'Indexed',
  upload: 'Upload',
  security_review: 'Security review',
  html: 'HTML',
  url_fetch: 'Fetched page',
}

function humanizeDocumentType(raw: string | undefined | null): string {
  if (raw == null || !String(raw).trim()) return 'Other'
  const key = String(raw).trim().toLowerCase()
  if (DOCUMENT_TYPE_LABELS[key]) return DOCUMENT_TYPE_LABELS[key]
  return key
    .split(/[_\s]+/)
    .filter(Boolean)
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase())
    .join(' ')
}

function apiBase() {
  return process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'
}

export default function IndexedDocumentsPage() {
  const [mounted, setMounted] = useState(false)
  const [skip, setSkip] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [payload, setPayload] = useState<IndexedDocumentsListResponse | null>(null)
  const [startingByDocId, setStartingByDocId] = useState<Record<string, boolean>>({})
  const [reviewBanner, setReviewBanner] = useState<{
    kind: 'success' | 'error'
    message: string
    analysisId?: string
  } | null>(null)
  const [searchInput, setSearchInput] = useState('')
  const [searchQuery, setSearchQuery] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const params = new URLSearchParams({ skip: String(skip), limit: String(PAGE_SIZE) })
      if (searchQuery.trim()) params.set('q', searchQuery.trim())
      const res = await fetch(`${apiBase()}/api/documents/indexed?${params.toString()}`, {
        cache: 'no-store',
      })
      if (!res.ok) throw new Error((await res.text()) || `HTTP ${res.status}`)
      const data: IndexedDocumentsListResponse = await res.json()
      setPayload(data)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load documents')
      setPayload(null)
    } finally {
      setLoading(false)
    }
  }, [skip, searchQuery])

  const runSearch = useCallback(() => {
    setSearchQuery(searchInput.trim())
    setSkip(0)
  }, [searchInput])

  const clearSearch = useCallback(() => {
    setSearchInput('')
    setSearchQuery('')
    setSkip(0)
  }, [])

  const startSecurityReview = useCallback(async (row: IndexedDocumentRow) => {
    setReviewBanner(null)
    setStartingByDocId((s) => ({ ...s, [row.id]: true }))
    try {
      const res = await fetch(`${apiBase()}/api/analysis/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          document_id: row.id,
          analysis_type: 'security_review',
          options: {},
        }),
      })
      const text = await res.text()
      if (!res.ok) {
        let detail = text
        try {
          const j = JSON.parse(text) as { detail?: string }
          if (j.detail) detail = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail)
        } catch {}
        throw new Error(detail || `HTTP ${res.status}`)
      }
      const data = JSON.parse(text) as AnalyzeAcceptedResponse
      setReviewBanner({
        kind: 'success',
        message: 'Security review started in the background.',
        analysisId: data.analysis_id,
      })
    } catch (e) {
      setReviewBanner({
        kind: 'error',
        message: e instanceof Error ? e.message : 'Failed to start security review',
      })
    } finally {
      setStartingByDocId((s) => {
        const next = { ...s }
        delete next[row.id]
        return next
      })
    }
  }, [])

  useEffect(() => setMounted(true), [])
  useEffect(() => {
    if (mounted) load()
  }, [mounted, load])

  if (!mounted) return null

  const total = payload?.total ?? 0
  const hasPrev = skip > 0
  const hasNext = payload != null && skip + PAGE_SIZE < total

  return (
    <PageShell
      crumbs={[{ label: 'Reviews' }, { label: 'Documents' }]}
      title="Documents"
      description={total > 0 ? `${total} indexed documents` : 'Uploads, integrations, and fetched content in the search index.'}
      actions={
        <>
          <div className="relative">
            <MagnifyingGlassIcon className="absolute left-2 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-fg-subtle" />
            <input
              type="search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault()
                  runSearch()
                }
              }}
              placeholder="Search…"
              className="input !pl-7 !py-1 h-8 w-56"
              aria-label="Search documents"
            />
          </div>
          {searchQuery && (
            <button type="button" onClick={clearSearch} disabled={loading} className="btn btn-ghost">
              Clear
            </button>
          )}
          <button type="button" onClick={runSearch} disabled={loading} className="btn btn-secondary">
            Search
          </button>
          <button type="button" onClick={() => load()} disabled={loading} className="btn btn-primary">
            <ArrowPathIcon className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </>
      }
    >
      <div className="panel">
        {reviewBanner && (
          <div
            className={`m-3 panel flex items-start justify-between gap-3 px-3 py-2.5 text-sm`}
            style={{
              borderColor:
                reviewBanner.kind === 'success'
                  ? 'rgb(var(--ok) / 0.35)'
                  : 'rgb(var(--bad) / 0.35)',
            }}
            role="status"
          >
            <p className="text-fg flex-1">{reviewBanner.message}</p>
            <div className="flex items-center gap-3 shrink-0">
              {reviewBanner.kind === 'success' && reviewBanner.analysisId && (
                <Link
                  href={`/reviews/${encodeURIComponent(reviewBanner.analysisId)}`}
                  className="text-[rgb(var(--accent))] hover:underline text-sm font-medium"
                >
                  View review
                </Link>
              )}
              <button
                type="button"
                onClick={() => setReviewBanner(null)}
                className="btn btn-ghost !p-1 !min-h-0 h-6 w-6"
                aria-label="Dismiss"
              >
                <XMarkIcon className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        )}

        {error && (
          <div className="m-3 px-3 py-2.5 text-sm badge-bad rounded-md border">
            {error}
          </div>
        )}

        {loading && !payload && (
          <div className="p-12 text-center text-sm text-fg-muted">Loading documents…</div>
        )}

        {!loading && payload && payload.documents.length === 0 && !error && (
          <div className="p-12 text-center text-sm text-fg-muted">
            {searchQuery.trim()
              ? 'No documents match your search.'
              : 'No documents yet. Upload a document or connect integrations.'}
          </div>
        )}

        {payload && payload.documents.length > 0 && (
          <>
            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Title</th>
                    <th>Format</th>
                    <th>Date</th>
                    <th>Links</th>
                    <th className="text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {payload.documents.map((row) => (
                    <tr key={`${row.pinecone_namespace ?? 'ns'}-${row.id}`}>
                      <td className="max-w-md">
                        <div className="font-medium text-fg truncate" title={row.filename || row.id}>
                          {row.filename || row.id}
                        </div>
                      </td>
                      <td className="whitespace-nowrap text-fg-muted">
                        {humanizeDocumentType(row.document_type)}
                      </td>
                      <td className="whitespace-nowrap text-fg-muted">
                        {row.uploaded_at ? new Date(row.uploaded_at).toLocaleString() : '—'}
                      </td>
                      <td className="min-w-[10rem]">
                        <div className="flex flex-col gap-1 text-xs">
                          {row.source_url && (
                            <a
                              href={row.source_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-[rgb(var(--accent))] hover:underline break-all"
                            >
                              Original
                            </a>
                          )}
                          <Link
                            href={`/analysis?documentId=${encodeURIComponent(row.id)}`}
                            className="text-[rgb(var(--accent))] hover:underline"
                          >
                            Analysis
                          </Link>
                        </div>
                      </td>
                      <td className="text-right whitespace-nowrap">
                        <button
                          type="button"
                          disabled={!!startingByDocId[row.id]}
                          onClick={() => startSecurityReview(row)}
                          className="btn btn-primary"
                        >
                          {startingByDocId[row.id] ? (
                            <>
                              <ArrowPathIcon className="w-3.5 h-3.5 animate-spin" />
                              Starting…
                            </>
                          ) : (
                            <>
                              <PlayCircleIcon className="w-3.5 h-3.5" />
                              Start review
                            </>
                          )}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {total > PAGE_SIZE && (
              <div className="flex items-center justify-between px-4 py-2.5 border-t border-border bg-panel-2 text-sm text-fg-muted">
                <span>
                  Showing {skip + 1}–{Math.min(skip + PAGE_SIZE, total)} of {total}
                </span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={!hasPrev || loading}
                    onClick={() => setSkip((s) => Math.max(0, s - PAGE_SIZE))}
                    className="btn btn-secondary"
                  >
                    <ChevronLeftIcon className="w-3.5 h-3.5" />
                    Previous
                  </button>
                  <button
                    type="button"
                    disabled={!hasNext || loading}
                    onClick={() => setSkip((s) => s + PAGE_SIZE)}
                    className="btn btn-secondary"
                  >
                    Next
                    <ChevronRightIcon className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </PageShell>
  )
}
