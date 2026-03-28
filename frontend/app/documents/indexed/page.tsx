'use client'

import { useState, useEffect, useCallback } from 'react'
import Link from 'next/link'
import {
  ArrowLeftIcon,
  ArrowPathIcon,
  DocumentMagnifyingGlassIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  PlayCircleIcon,
  XMarkIcon,
  MagnifyingGlassIcon
} from '@heroicons/react/24/outline'
import Header from '@/components/Header'
import SidebarNavigation from '@/components/SidebarNavigation'
import BreadcrumbNav from '@/components/BreadcrumbNav'
import PageTransition from '@/components/PageTransition'
import { useDarkMode } from '@/contexts/DarkModeContext'
import { useRouter } from 'next/navigation'
import type { IndexedDocumentRow, IndexedDocumentsListResponse } from '@/types'

interface AnalyzeAcceptedResponse {
  analysis_id: string
  status?: string
}

const PAGE_SIZE = 50

/** Display labels for raw `document_type` values from the API */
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
  const router = useRouter()
  const { darkMode } = useDarkMode()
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
      const params = new URLSearchParams({
        skip: String(skip),
        limit: String(PAGE_SIZE)
      })
      if (searchQuery.trim()) {
        params.set('q', searchQuery.trim())
      }
      const res = await fetch(`${apiBase()}/api/documents/indexed?${params.toString()}`, {
        cache: 'no-store'
      })
      if (!res.ok) {
        const text = await res.text()
        throw new Error(text || `HTTP ${res.status}`)
      }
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
          options: {}
        })
      })
      const text = await res.text()
      if (!res.ok) {
        let detail = text
        try {
          const j = JSON.parse(text) as { detail?: string }
          if (j.detail) detail = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail)
        } catch {
          /* use raw text */
        }
        throw new Error(detail || `HTTP ${res.status}`)
      }
      const data = JSON.parse(text) as AnalyzeAcceptedResponse
      setReviewBanner({
        kind: 'success',
        message: 'Security review started in the background.',
        analysisId: data.analysis_id
      })
    } catch (e) {
      setReviewBanner({
        kind: 'error',
        message: e instanceof Error ? e.message : 'Failed to start security review'
      })
    } finally {
      setStartingByDocId((s) => {
        const next = { ...s }
        delete next[row.id]
        return next
      })
    }
  }, [])

  useEffect(() => {
    setMounted(true)
  }, [])

  useEffect(() => {
    if (mounted) load()
  }, [mounted, load])

  if (!mounted) return null

  const total = payload?.total ?? 0
  const hasPrev = skip > 0
  const hasNext = payload != null && skip + PAGE_SIZE < total

  return (
    <div className={`min-h-screen ${darkMode ? 'bg-gray-900' : 'bg-gray-50'} overflow-x-hidden`}>
      <div className="flex h-screen overflow-hidden">
        <SidebarNavigation />
        <div className="flex-1 flex flex-col overflow-hidden">
          <Header />
          <div className="flex-1 overflow-y-auto">
            <div className="w-full max-w-full mx-auto px-3 sm:px-4 lg:px-6 py-2 lg:py-4">
              <div className={`${darkMode ? 'text-white' : 'text-gray-900'} min-w-0`}>
                <div className="mb-4">
                  <BreadcrumbNav
                    items={[
                      { label: 'Dashboard', href: '/' },
                      { label: 'Documents', active: true }
                    ]}
                    darkMode={darkMode}
                  />
                </div>
                <PageTransition isEntering={true}>
                  <div className="mb-4 sm:mb-6">
                    <div
                      className={`flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 p-4 sm:p-6 rounded-xl ${
                        darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
                      } border shadow-sm`}
                    >
                      <div className="flex items-start gap-4">
                        <button
                          type="button"
                          onClick={() => router.push('/documents')}
                          className={`flex items-center gap-2 px-3 py-2 rounded-lg shrink-0 ${
                            darkMode
                              ? 'bg-gray-700 text-gray-300 hover:bg-gray-600'
                              : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                          } transition-colors`}
                        >
                          <ArrowLeftIcon className="h-4 w-4" />
                          Back
                        </button>
                        <div className="flex items-center gap-3 min-w-0">
                          <div
                            className={`p-2 rounded-lg ${darkMode ? 'bg-violet-900/50' : 'bg-violet-100'}`}
                          >
                            <DocumentMagnifyingGlassIcon
                              className={`h-6 w-6 ${darkMode ? 'text-violet-300' : 'text-violet-700'}`}
                            />
                          </div>
                          <div className="min-w-0">
                            <h1
                              className={`text-xl sm:text-2xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}
                            >
                              Documents
                            </h1>
                            <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                              Uploads, integrations, and fetched content in the search index.{' '}
                              {total > 0 && (
                                <span className="font-medium">{total} total</span>
                              )}
                            </p>
                          </div>
                        </div>
                      </div>
                      <div className="flex flex-col sm:flex-row gap-3 w-full sm:w-auto sm:items-center sm:justify-end">
                        <div className="flex flex-col xs:flex-row gap-2 min-w-0 flex-1 sm:max-w-md">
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
                            placeholder="Search by title, filename, or ID…"
                            className={`flex-1 min-w-0 px-3 py-2 rounded-lg text-sm border ${
                              darkMode
                                ? 'bg-gray-900 border-gray-600 text-white placeholder:text-gray-500'
                                : 'bg-white border-gray-300 text-gray-900 placeholder:text-gray-400'
                            }`}
                            aria-label="Search documents"
                          />
                          <div className="flex gap-2 shrink-0">
                            <button
                              type="button"
                              onClick={runSearch}
                              disabled={loading}
                              className={`inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium ${
                                darkMode
                                  ? 'bg-gray-700 text-white hover:bg-gray-600 disabled:opacity-50'
                                  : 'bg-gray-800 text-white hover:bg-gray-900 disabled:opacity-50'
                              }`}
                            >
                              <MagnifyingGlassIcon className="h-4 w-4" />
                              Search
                            </button>
                            {searchQuery ? (
                              <button
                                type="button"
                                onClick={clearSearch}
                                disabled={loading}
                                className={`inline-flex items-center justify-center px-3 py-2 rounded-lg text-sm font-medium ${
                                  darkMode
                                    ? 'bg-gray-700/60 text-gray-300 hover:bg-gray-600 disabled:opacity-50'
                                    : 'bg-gray-100 text-gray-700 hover:bg-gray-200 disabled:opacity-50'
                                }`}
                              >
                                Clear
                              </button>
                            ) : null}
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => load()}
                          disabled={loading}
                          className={`inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg text-sm font-medium shrink-0 ${
                            darkMode
                              ? 'bg-gray-700 text-white hover:bg-gray-600 disabled:opacity-50'
                              : 'bg-primary-600 text-white hover:bg-primary-700 disabled:opacity-50'
                          }`}
                        >
                          <ArrowPathIcon className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
                          Refresh
                        </button>
                      </div>
                    </div>
                  </div>
                </PageTransition>

                <div
                  className={`rounded-xl border shadow-lg overflow-hidden ${
                    darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
                  }`}
                >
                  {reviewBanner && (
                    <div
                      className={`m-4 p-4 rounded-lg flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 ${
                        reviewBanner.kind === 'success'
                          ? darkMode
                            ? 'bg-emerald-900/35 text-emerald-100 border border-emerald-800/60'
                            : 'bg-emerald-50 text-emerald-900 border border-emerald-200'
                          : darkMode
                            ? 'bg-red-900/35 text-red-100 border border-red-800/60'
                            : 'bg-red-50 text-red-900 border border-red-200'
                      }`}
                      role="status"
                    >
                      <p className="text-sm flex-1">{reviewBanner.message}</p>
                      <div className="flex items-center gap-3 shrink-0">
                        {reviewBanner.kind === 'success' && reviewBanner.analysisId && (
                          <Link
                            href={`/reviews/${encodeURIComponent(reviewBanner.analysisId)}`}
                            className={`text-sm font-medium underline ${
                              darkMode ? 'text-emerald-200' : 'text-emerald-800'
                            }`}
                          >
                            View review
                          </Link>
                        )}
                        <button
                          type="button"
                          onClick={() => setReviewBanner(null)}
                          className={`p-1 rounded ${darkMode ? 'hover:bg-white/10' : 'hover:bg-black/5'}`}
                          aria-label="Dismiss"
                        >
                          <XMarkIcon className="h-5 w-5" />
                        </button>
                      </div>
                    </div>
                  )}
                  {error && (
                    <div
                      className={`m-4 p-4 rounded-lg text-sm ${
                        darkMode ? 'bg-red-900/30 text-red-200' : 'bg-red-50 text-red-800'
                      }`}
                    >
                      {error}
                    </div>
                  )}
                  {loading && !payload && (
                    <div className={`p-12 text-center text-sm ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                      Loading documents…
                    </div>
                  )}
                  {!loading && payload && payload.documents.length === 0 && !error && (
                    <div className={`p-12 text-center text-sm ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                      {searchQuery.trim()
                        ? 'No documents match your search.'
                        : 'No documents yet. Upload a document or connect integrations.'}
                    </div>
                  )}
                  {payload && payload.documents.length > 0 && (
                    <>
                      <div className="overflow-x-auto">
                        <table className="min-w-full text-sm">
                          <thead
                            className={`${
                              darkMode ? 'bg-gray-900/50 text-gray-300' : 'bg-gray-50 text-gray-700'
                            } text-left`}
                          >
                            <tr>
                              <th className="px-4 py-3 font-semibold">Title</th>
                              <th className="px-4 py-3 font-semibold whitespace-nowrap">Format</th>
                              <th className="px-4 py-3 font-semibold whitespace-nowrap">Date</th>
                              <th className="px-4 py-3 font-semibold whitespace-nowrap">Links</th>
                              <th className="px-4 py-3 font-semibold text-right">Actions</th>
                            </tr>
                          </thead>
                          <tbody className={darkMode ? 'divide-y divide-gray-700' : 'divide-y divide-gray-200'}>
                            {payload.documents.map((row) => (
                              <tr
                                key={`${row.pinecone_namespace ?? 'ns'}-${row.id}`}
                                className={darkMode ? 'hover:bg-gray-700/30' : 'hover:bg-gray-50'}
                              >
                                <td className="px-4 py-3 max-w-md">
                                  <div
                                    className={`font-medium truncate ${darkMode ? 'text-white' : 'text-gray-900'}`}
                                    title={row.filename || row.id}
                                  >
                                    {row.filename || row.id}
                                  </div>
                                </td>
                                <td className="px-4 py-3 whitespace-nowrap text-gray-500 dark:text-gray-400">
                                  {humanizeDocumentType(row.document_type)}
                                </td>
                                <td className="px-4 py-3 whitespace-nowrap text-gray-500 dark:text-gray-400">
                                  {row.uploaded_at
                                    ? new Date(row.uploaded_at).toLocaleString()
                                    : '—'}
                                </td>
                                <td className="px-4 py-3 align-top min-w-[10rem]">
                                  <div className="flex flex-col gap-1.5 text-xs">
                                    {row.source_url ? (
                                      <a
                                        href={row.source_url}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className={
                                          darkMode
                                            ? 'text-primary-400 hover:underline break-all'
                                            : 'text-primary-600 hover:underline break-all'
                                        }
                                      >
                                        Original
                                      </a>
                                    ) : null}
                                    <Link
                                      href={`/analysis?documentId=${encodeURIComponent(row.id)}`}
                                      className={
                                        darkMode
                                          ? 'text-primary-400 hover:underline'
                                          : 'text-primary-600 hover:underline'
                                      }
                                    >
                                      Analysis
                                    </Link>
                                  </div>
                                </td>
                                <td className="px-4 py-3 text-right whitespace-nowrap">
                                  <div className="flex flex-col sm:flex-row items-end sm:items-center justify-end gap-2">
                                    <button
                                      type="button"
                                      disabled={!!startingByDocId[row.id]}
                                      onClick={() => startSecurityReview(row)}
                                      className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                                        darkMode
                                          ? 'bg-primary-600 text-white hover:bg-primary-500 disabled:opacity-50 disabled:cursor-not-allowed'
                                          : 'bg-primary-600 text-white hover:bg-primary-700 disabled:opacity-50 disabled:cursor-not-allowed'
                                      }`}
                                    >
                                      {startingByDocId[row.id] ? (
                                        <>
                                          <ArrowPathIcon className="h-4 w-4 animate-spin" />
                                          Starting…
                                        </>
                                      ) : (
                                        <>
                                          <PlayCircleIcon className="h-4 w-4" />
                                          Start review
                                        </>
                                      )}
                                    </button>
                                  </div>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      {total > PAGE_SIZE && (
                        <div
                          className={`flex items-center justify-between px-4 py-3 border-t ${
                            darkMode ? 'border-gray-700 bg-gray-900/30' : 'border-gray-200 bg-gray-50'
                          }`}
                        >
                          <span className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                            Showing {skip + 1}–{Math.min(skip + PAGE_SIZE, total)} of {total}
                          </span>
                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              disabled={!hasPrev || loading}
                              onClick={() => setSkip((s) => Math.max(0, s - PAGE_SIZE))}
                              className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-sm font-medium ${
                                darkMode
                                  ? 'bg-gray-700 text-white hover:bg-gray-600 disabled:opacity-40'
                                  : 'bg-white border border-gray-300 text-gray-700 hover:bg-gray-50 disabled:opacity-40'
                              }`}
                            >
                              <ChevronLeftIcon className="h-4 w-4" />
                              Previous
                            </button>
                            <button
                              type="button"
                              disabled={!hasNext || loading}
                              onClick={() => setSkip((s) => s + PAGE_SIZE)}
                              className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-sm font-medium ${
                                darkMode
                                  ? 'bg-gray-700 text-white hover:bg-gray-600 disabled:opacity-40'
                                  : 'bg-white border border-gray-300 text-gray-700 hover:bg-gray-50 disabled:opacity-40'
                              }`}
                            >
                              Next
                              <ChevronRightIcon className="h-4 w-4" />
                            </button>
                          </div>
                        </div>
                      )}
                    </>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
