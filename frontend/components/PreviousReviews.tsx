'use client'

import React, { useState, useEffect, useCallback, memo } from 'react'
import Link from 'next/link'
import { Analysis } from '@/types'
import {
  TrashIcon,
  EyeIcon,
  DocumentTextIcon,
  ExclamationTriangleIcon,
  CheckCircleIcon,
  ArrowPathIcon,
  MagnifyingGlassIcon,
  ArrowTopRightOnSquareIcon,
  CalendarIcon,
} from '@heroicons/react/24/outline'
import { formatToLocalDateTime } from '../lib/dateUtils'

interface PreviousReviewsProps {
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
  onAnalysisSelected: (analysis: Analysis) => void
}

function priorityBadge(priority: string) {
  switch (priority) {
    case 'P0':
      return 'badge-crit'
    case 'P1':
      return 'badge-bad'
    case 'P2':
      return 'badge-warn'
    case 'P3':
      return 'badge-accent'
    default:
      return 'badge-neutral'
  }
}

const AnalysisCard = memo(
  ({
    analysis,
    onAnalysisSelected,
    onDeleteAnalysis,
    deletingId,
  }: {
    analysis: Analysis
    onAnalysisSelected: (analysis: Analysis) => void
    onDeleteAnalysis: (analysisId: string) => void
    deletingId: string | null
  }) => {
    const priority = analysis.findings?.[0]?.priority || 'P3'
    const hasCritical = priority === 'P0' || analysis.findings?.[0]?.severity === 'critical'

    return (
      <div className="panel p-4">
        <div className="flex items-start justify-between gap-4">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-2">
              {hasCritical ? (
                <ExclamationTriangleIcon
                  className="h-4 w-4 flex-shrink-0"
                  style={{ color: 'rgb(var(--bad))' }}
                />
              ) : (
                <CheckCircleIcon
                  className="h-4 w-4 flex-shrink-0"
                  style={{ color: 'rgb(var(--ok))' }}
                />
              )}
              <h3 className="text-sm font-semibold text-fg truncate">
                {analysis.document_title || 'Security review'}
              </h3>
              <span className={`badge ${priorityBadge(priority)}`}>{priority}</span>
            </div>

            <div className="flex items-center flex-wrap gap-x-4 gap-y-1 mb-2 text-xs text-fg-muted">
              <span className="inline-flex items-center gap-1">
                <CalendarIcon className="h-3.5 w-3.5" />
                {formatToLocalDateTime(analysis.timestamp)}
              </span>
              <span className="inline-flex items-center gap-1">
                <EyeIcon className="h-3.5 w-3.5" />
                <span className="tabular-nums">{analysis.components?.length || 0}</span> components
              </span>
              <span className="inline-flex items-center gap-1">
                <DocumentTextIcon className="h-3.5 w-3.5" />
                <span className="tabular-nums">{analysis.findings?.length || 0}</span> findings
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="tabular-nums">
                  {Math.round(analysis.confidence_score * 100)}%
                </span>{' '}
                confidence
              </span>
            </div>

            {analysis.summary?.executive_summary && (
              <p className="text-xs text-fg-muted line-clamp-2">
                {analysis.summary.executive_summary.substring(0, 220)}
                {analysis.summary.executive_summary.length > 220 ? '…' : ''}
              </p>
            )}
          </div>

          <div className="flex items-center gap-1.5 flex-shrink-0">
            <Link
              href={`/reviews/${analysis.analysis_id}`}
              target="_blank"
              rel="noopener noreferrer"
              className="btn btn-primary"
              title="View full review"
            >
              <EyeIcon className="h-3.5 w-3.5" />
              View
            </Link>
            <button
              onClick={() => onAnalysisSelected(analysis)}
              className="btn btn-outline"
              title="Start chat about this review"
            >
              <ArrowTopRightOnSquareIcon className="h-3.5 w-3.5" />
              Chat
            </button>
            <button
              onClick={() => onDeleteAnalysis(analysis.analysis_id)}
              disabled={deletingId === analysis.analysis_id}
              className="btn btn-outline"
              title="Delete review"
              style={{ color: 'rgb(var(--bad))' }}
            >
              {deletingId === analysis.analysis_id ? (
                <div className="h-3.5 w-3.5 rounded-full border border-border border-t-accent animate-spin" />
              ) : (
                <TrashIcon className="h-3.5 w-3.5" />
              )}
              {deletingId === analysis.analysis_id ? 'Deleting…' : 'Delete'}
            </button>
          </div>
        </div>
      </div>
    )
  }
)

AnalysisCard.displayName = 'AnalysisCard'

export default function PreviousReviews({ onAnalysisSelected }: PreviousReviewsProps) {
  const [analyses, setAnalyses] = useState<Analysis[]>([])
  const [filteredAnalyses, setFilteredAnalyses] = useState<Analysis[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [filterPriority, setFilterPriority] = useState<string>('all')
  const [sortBy, setSortBy] = useState<'date' | 'findings' | 'confidence'>('date')

  const [currentPage, setCurrentPage] = useState(1)
  const [pageSize] = useState(15)
  const [totalCount, setTotalCount] = useState(0)

  const apiBaseUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

  const stats = React.useMemo(
    () => ({
      total: analyses.length,
      critical: analyses.filter((a) => a.findings?.[0]?.priority === 'P0').length,
      high: analyses.filter((a) => a.findings?.[0]?.priority === 'P1').length,
      avgConfidence:
        analyses.length > 0
          ? Math.round(
              (analyses.reduce((sum, a) => sum + a.confidence_score, 0) / analyses.length) * 100
            )
          : 0,
    }),
    [analyses]
  )

  const fetchAnalyses = useCallback(
    async (page: number = 1) => {
      try {
        setLoading(true)
        setError(null)

        const fetchLimit = 15
        const skip = (page - 1) * fetchLimit

        const response = await fetch(
          `${apiBaseUrl}/api/analysis/analyses?skip=${skip}&limit=${fetchLimit}`
        )
        if (!response.ok) throw new Error(`Failed to fetch: ${response.status}`)

        const data = await response.json()

        const parsedAnalyses = Array.isArray(data) ? data : data.analyses || []
        const totalCountNext = data.total_count || parsedAnalyses.length

        setAnalyses(parsedAnalyses)
        setCurrentPage(page)
        setTotalCount(totalCountNext)
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load analyses')
      } finally {
        setLoading(false)
      }
    },
    [apiBaseUrl]
  )

  const handleRefresh = useCallback(() => {
    fetchAnalyses(1)
  }, [fetchAnalyses])

  const handlePageChange = useCallback(
    (newPage: number) => {
      fetchAnalyses(newPage)
    },
    [fetchAnalyses]
  )

  useEffect(() => {
    fetchAnalyses()
  }, [fetchAnalyses])

  useEffect(() => {
    const timeoutId = setTimeout(() => {
      let filtered = [...analyses]

      if (searchQuery) {
        const query = searchQuery.toLowerCase()
        filtered = filtered.filter((analysis) =>
          (analysis.document_title || '').toLowerCase().includes(query)
        )
      }

      if (filterPriority !== 'all') {
        filtered = filtered.filter(
          (analysis) => analysis.findings?.[0]?.priority === filterPriority
        )
      }

      filtered.sort((a, b) => {
        switch (sortBy) {
          case 'date':
            return new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
          case 'findings':
            return (b.findings?.length || 0) - (a.findings?.length || 0)
          case 'confidence':
            return b.confidence_score - a.confidence_score
          default:
            return 0
        }
      })

      setFilteredAnalyses(filtered)
    }, 300)

    return () => clearTimeout(timeoutId)
  }, [analyses, searchQuery, filterPriority, sortBy])

  const handleDeleteAnalysis = async (analysisId: string) => {
    if (!confirm('Delete this security review?')) return

    try {
      setDeletingId(analysisId)
      const response = await fetch(`${apiBaseUrl}/api/analysis/analyses/${analysisId}`, {
        method: 'DELETE',
      })
      if (!response.ok) throw new Error('Delete failed')
      setAnalyses((prev) => prev.filter((a) => a.analysis_id !== analysisId))
    } catch (err) {
      setError('Failed to delete analysis')
    } finally {
      setDeletingId(null)
    }
  }

  const totalPages = Math.ceil(totalCount / pageSize)

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12 text-fg-muted">
        <div className="text-center">
          <div className="animate-spin rounded-full h-5 w-5 border-2 border-border border-t-accent mx-auto mb-2" />
          <p className="text-sm">Loading reviews…</p>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="text-center">
          <ExclamationTriangleIcon
            className="h-10 w-10 mx-auto mb-3"
            style={{ color: 'rgb(var(--bad))' }}
          />
          <p className="text-sm mb-3" style={{ color: 'rgb(var(--bad))' }}>
            {error}
          </p>
          <button onClick={handleRefresh} className="btn btn-primary">
            Retry
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-sm text-fg-muted">
          <span className="font-mono tabular-nums">
            {totalCount > 0 ? (currentPage - 1) * pageSize + 1 : 0}–
            {Math.min(currentPage * pageSize, totalCount)}
          </span>{' '}
          of <span className="font-mono tabular-nums">{totalCount}</span> reviews
        </h1>
        <button onClick={handleRefresh} className="btn btn-outline">
          <ArrowPathIcon className="w-3.5 h-3.5" />
          Refresh
        </button>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div className="kpi">
          <div className="kpi-label">Total</div>
          <div className="kpi-value">{stats.total}</div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Critical</div>
          <div className="kpi-value" style={{ color: 'rgb(var(--crit))' }}>
            {stats.critical}
          </div>
        </div>
        <div className="kpi">
          <div className="kpi-label">High</div>
          <div className="kpi-value" style={{ color: 'rgb(var(--bad))' }}>
            {stats.high}
          </div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Avg confidence</div>
          <div className="kpi-value" style={{ color: 'rgb(var(--ok))' }}>
            {stats.avgConfidence}%
          </div>
        </div>
      </div>

      <div className="panel p-3">
        <div className="flex gap-2">
          <div className="relative flex-1">
            <MagnifyingGlassIcon className="absolute left-2.5 top-1/2 -translate-y-1/2 h-4 w-4 text-fg-subtle" />
            <input
              type="text"
              placeholder="Search by title…"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="input pl-8"
            />
          </div>
          <select
            value={filterPriority}
            onChange={(e) => setFilterPriority(e.target.value)}
            className="input w-auto"
          >
            <option value="all">All priorities</option>
            <option value="P0">P0</option>
            <option value="P1">P1</option>
            <option value="P2">P2</option>
            <option value="P3">P3</option>
          </select>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as 'date' | 'findings' | 'confidence')}
            className="input w-auto"
          >
            <option value="date">Date</option>
            <option value="findings">Findings</option>
            <option value="confidence">Confidence</option>
          </select>
        </div>
      </div>

      {filteredAnalyses.length === 0 ? (
        <div className="panel p-10 text-center">
          <DocumentTextIcon className="h-10 w-10 mx-auto mb-3 text-fg-subtle" />
          <h3 className="text-sm font-semibold text-fg mb-1">No reviews found</h3>
          <p className="text-xs text-fg-muted">
            {searchQuery || filterPriority !== 'all'
              ? 'Try adjusting your search or filter criteria.'
              : 'Upload a document and start your first security analysis.'}
          </p>
        </div>
      ) : (
        <>
          <div className="space-y-2">
            {filteredAnalyses.map((analysis: Analysis) => (
              <AnalysisCard
                key={analysis.analysis_id}
                analysis={analysis}
                onAnalysisSelected={onAnalysisSelected}
                onDeleteAnalysis={handleDeleteAnalysis}
                deletingId={deletingId}
              />
            ))}
          </div>

          {totalPages > 1 && (
            <div className="panel p-3 flex items-center justify-between">
              <div className="flex items-center gap-1.5">
                <button
                  onClick={() => handlePageChange(Math.max(1, currentPage - 1))}
                  disabled={currentPage === 1}
                  className="btn btn-outline"
                >
                  Previous
                </button>
                <div className="flex items-center gap-1">
                  {Array.from({ length: Math.min(5, totalPages) }, (_, i) => {
                    let pageNum = i + 1
                    if (totalPages > 5 && currentPage > 3) pageNum = currentPage - 2 + i
                    if (pageNum > totalPages) pageNum = totalPages
                    const active = currentPage === pageNum
                    return (
                      <button
                        key={pageNum}
                        onClick={() => handlePageChange(pageNum)}
                        className={`h-8 w-8 inline-flex items-center justify-center rounded border text-xs tabular-nums transition-colors ${
                          active
                            ? 'bg-accent border-accent text-white'
                            : 'bg-panel border-border text-fg hover:bg-panel-2'
                        }`}
                      >
                        {pageNum}
                      </button>
                    )
                  })}
                </div>
                <button
                  onClick={() => handlePageChange(Math.min(totalPages, currentPage + 1))}
                  disabled={currentPage === totalPages}
                  className="btn btn-outline"
                >
                  Next
                </button>
              </div>

              <span className="text-xs text-fg-subtle">
                <span className="font-mono tabular-nums">{totalCount}</span> total reviews
              </span>
            </div>
          )}
        </>
      )}
    </div>
  )
}
