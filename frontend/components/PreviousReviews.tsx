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
  ClockIcon,
  ArrowPathIcon,
  MagnifyingGlassIcon,
  ArrowTopRightOnSquareIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  CalendarIcon
} from '@heroicons/react/24/outline'
import { formatToLocalDateTime } from '../lib/dateUtils'

interface PreviousReviewsProps {
  darkMode: boolean
  onAnalysisSelected: (analysis: Analysis) => void
}

// Optimized analysis card for list layout (full width)
const AnalysisCard = memo(({ 
  analysis, 
  darkMode, 
  onAnalysisSelected, 
  onDeleteAnalysis, 
  deletingId 
}: {
  analysis: Analysis
  darkMode: boolean
  onAnalysisSelected: (analysis: Analysis) => void
  onDeleteAnalysis: (analysisId: string) => void
  deletingId: string | null
}) => {
  // Single check for risk level - no loops
  const hasCritical = analysis.findings?.[0]?.priority === 'P0' || analysis.findings?.[0]?.severity === 'critical'
  
  return (
    <div className={`border rounded-lg p-4 hover:shadow-md transition-shadow ${
      darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
    }`}>
      <div className="flex items-center justify-between">
        <div className="flex-1 min-w-0">
          {/* Header - no calculations */}
          <div className="flex items-center space-x-3 mb-3">
            {hasCritical ? (
              <ExclamationTriangleIcon className="h-5 w-5 text-red-500 flex-shrink-0" />
            ) : (
              <CheckCircleIcon className="h-5 w-5 text-green-500 flex-shrink-0" />
            )}
            <h3 className={`text-base font-semibold truncate ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              {analysis.document_title || 'Security Review'}
            </h3>
            <span className={`px-3 py-1 text-sm font-semibold rounded flex-shrink-0 ${
              analysis.findings?.[0]?.priority === 'P0' ? (darkMode ? 'bg-red-900/30 text-red-400' : 'bg-red-50 text-red-700') :
              analysis.findings?.[0]?.priority === 'P1' ? (darkMode ? 'bg-yellow-900/30 text-yellow-400' : 'bg-yellow-50 text-yellow-700') :
              darkMode ? 'bg-gray-700/50 text-gray-400' : 'bg-gray-50 text-gray-600'
            }`}>
              {analysis.findings?.[0]?.priority || 'P3'}
            </span>
          </div>

          {/* Metadata - direct access only */}
          <div className="flex items-center space-x-6 mb-3 text-sm text-gray-500">
            <span className="flex items-center space-x-1">
              <CalendarIcon className="h-4 w-4" />
              <span>{formatToLocalDateTime(analysis.timestamp)}</span>
            </span>
            <span className="flex items-center space-x-1">
              <EyeIcon className="h-4 w-4" />
              <span>{analysis.components?.length || 0} comps</span>
            </span>
            <span className="flex items-center space-x-1">
              <DocumentTextIcon className="h-4 w-4" />
              <span>{analysis.findings?.length || 0} findings</span>
            </span>
            <span className="flex items-center space-x-1">
              <div className="h-4 w-4">⚡</div>
              <span>{Math.round(analysis.confidence_score * 100)}%</span>
            </span>
          </div>

          {/* Summary - no truncation logic */}
          {analysis.summary?.executive_summary && (
            <div className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} mb-3`}>
              {analysis.summary.executive_summary.substring(0, 200)}
              {analysis.summary.executive_summary.length > 200 ? '...' : ''}
            </div>
          )}
        </div>

        {/* Action Buttons - simplified and useful */}
        <div className="flex items-center space-x-3 ml-6 flex-shrink-0">
          <Link
            href={`/reviews/${analysis.analysis_id}`}
            target="_blank"
            rel="noopener noreferrer"
            className={`flex items-center px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200 ${
              darkMode 
                ? 'bg-blue-600 text-white hover:bg-blue-700 hover:shadow-lg hover:scale-105' 
                : 'bg-blue-600 text-white hover:bg-blue-700 hover:shadow-lg hover:scale-105'
            }`}
            title="View full review details"
          >
            <EyeIcon className="h-4 w-4 mr-2" />
            View Review
          </Link>
          <button
            onClick={() => onAnalysisSelected(analysis)}
            className={`flex items-center px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200 ${
              darkMode 
                ? 'bg-gray-700 text-white hover:bg-gray-600 hover:shadow-md hover:scale-105' 
                : 'bg-gray-100 text-gray-900 hover:bg-gray-200 hover:shadow-md hover:scale-105'
            }`}
            title="Start chat about this review"
          >
            <ArrowTopRightOnSquareIcon className="h-4 w-4 mr-2" />
            Chat
          </button>
          <button
            onClick={() => onDeleteAnalysis(analysis.analysis_id)}
            disabled={deletingId === analysis.analysis_id}
            className={`flex items-center px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200 ${
              deletingId === analysis.analysis_id 
                ? 'opacity-50 cursor-not-allowed' 
                : darkMode 
                  ? 'bg-red-600 text-white hover:bg-red-700 hover:shadow-lg hover:scale-105' 
                  : 'bg-red-600 text-white hover:bg-red-700 hover:shadow-lg hover:scale-105'
            }`}
            title="Delete review"
          >
            {deletingId === analysis.analysis_id ? (
              <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white mr-2"></div>
            ) : (
              <TrashIcon className="h-4 w-4 mr-2" />
            )}
            {deletingId === analysis.analysis_id ? 'Deleting...' : 'Delete'}
          </button>
        </div>
      </div>
    </div>
  )
})

AnalysisCard.displayName = 'AnalysisCard'

export default function PreviousReviews({ darkMode, onAnalysisSelected }: PreviousReviewsProps) {
  const [analyses, setAnalyses] = useState<Analysis[]>([])
  const [filteredAnalyses, setFilteredAnalyses] = useState<Analysis[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [filterPriority, setFilterPriority] = useState<string>('all')
  const [sortBy, setSortBy] = useState<'date' | 'findings' | 'confidence'>('date')
  
  // Pagination
  const [currentPage, setCurrentPage] = useState(1)
  const [pageSize] = useState(15)
  const [totalCount, setTotalCount] = useState(0)

  const apiBaseUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

  // FIX 1: Memoize expensive stats calculation
  const stats = React.useMemo(() => ({
    total: analyses.length,
    critical: analyses.filter(a => a.findings?.[0]?.priority === 'P0').length,
    high: analyses.filter(a => a.findings?.[0]?.priority === 'P1').length,
    avgConfidence: analyses.length > 0 
      ? Math.round(analyses.reduce((sum, a) => sum + a.confidence_score, 0) / analyses.length * 100)
      : 0
  }), [analyses])

  // Paginated fetch with 15 items per page using proper API
  const fetchAnalyses = useCallback(async (page: number = 1) => {
    try {
      setLoading(true)
      setError(null)

      const fetchLimit = 15
      const skip = (page - 1) * fetchLimit
      
      // Fetch data with pagination metadata
      const response = await fetch(`${apiBaseUrl}/api/analysis/analyses?skip=${skip}&limit=${fetchLimit}`)
      if (!response.ok) throw new Error(`Failed to fetch: ${response.status}`)
      
      const data = await response.json()
      
      // Handle new API response format
      const parsedAnalyses = Array.isArray(data) ? data : (data.analyses || [])
      const totalCount = data.total_count || parsedAnalyses.length
      const totalPages = data.total_pages || Math.ceil(totalCount / fetchLimit)
      
      setAnalyses(parsedAnalyses)
      setCurrentPage(page)
      setTotalCount(totalCount)
      
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load analyses')
    } finally {
      setLoading(false)
    }
  }, [apiBaseUrl])

  // Handler functions for button clicks
  const handleRefresh = useCallback(() => {
    fetchAnalyses(1)
  }, [fetchAnalyses])

  const handlePageChange = useCallback((newPage: number) => {
    fetchAnalyses(newPage)
  }, [fetchAnalyses])

  useEffect(() => {
    fetchAnalyses()
  }, [fetchAnalyses])

  // Ultra-fast filtering - minimal logic
  useEffect(() => {
    const timeoutId = setTimeout(() => {
      let filtered = [...analyses]

      // Fast search - single check
      if (searchQuery) {
        const query = searchQuery.toLowerCase()
        filtered = filtered.filter(analysis => 
          (analysis.document_title || '').toLowerCase().includes(query)
        )
      }

      // Fast priority filter - single check
      if (filterPriority !== 'all') {
        filtered = filtered.filter(analysis => 
          analysis.findings?.[0]?.priority === filterPriority
        )
      }

      // Fast sorting - simple comparison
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
      setCurrentPage(1)
    }, 300) // Reduced debounce for responsiveness

    return () => clearTimeout(timeoutId)
  }, [analyses, searchQuery, filterPriority, sortBy])

  // FIX 2: Memoize event handlers to prevent unnecessary re-renders
  const handleSearchChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    setSearchQuery(e.target.value)
  }, [])

  const handleFilterChange = useCallback((e: React.ChangeEvent<HTMLSelectElement>) => {
    setFilterPriority(e.target.value)
  }, [])

  const handleSortChange = useCallback((e: React.ChangeEvent<HTMLSelectElement>) => {
    setSortBy(e.target.value as 'date' | 'findings' | 'confidence')
  }, [])

  const handleDelete = useCallback((analysisId: string) => {
    setDeletingId(analysisId)
    // Simulate deletion
    setTimeout(() => {
      setAnalyses(prev => prev.filter(a => a.analysis_id !== analysisId))
      setFilteredAnalyses(prev => prev.filter(a => a.analysis_id !== analysisId))
      setDeletingId(null)
    }, 1000)
  }, [])

  // Simple pagination - use fetched analyses directly
  const totalPages = Math.ceil(totalCount / pageSize)
  const paginatedAnalyses = analyses.slice(0, pageSize) // Show only current page data

  const handleDeleteAnalysis = async (analysisId: string) => {
    if (!confirm('Delete this security review?')) return

    try {
      setDeletingId(analysisId)
      const response = await fetch(`${apiBaseUrl}/api/analysis/analyses/${analysisId}`, {
        method: 'DELETE',
      })
      if (!response.ok) throw new Error('Delete failed')
      setAnalyses(prev => prev.filter(a => a.analysis_id !== analysisId))
    } catch (err) {
      setError('Failed to delete analysis')
    } finally {
      setDeletingId(null)
    }
  }

  if (loading) {
    return (
      <div className={`min-h-screen flex items-center justify-center ${darkMode ? 'text-white' : 'text-gray-900'}`}>
        <div className="text-center">
          <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-blue-600 mx-auto mb-2"></div>
          <p>Loading reviews...</p>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className={`min-h-screen flex items-center justify-center ${darkMode ? 'text-white' : 'text-gray-900'}`}>
        <div className="text-center">
          <ExclamationTriangleIcon className="h-12 w-12 text-red-500 mx-auto mb-4" />
          <p className="text-red-500 mb-2">{error}</p>
          <button onClick={handleRefresh} className="btn-primary btn-sm">Retry</button>
        </div>
      </div>
    )
  }

  return (
    <div className={`min-h-screen ${darkMode ? 'text-white' : 'text-gray-900'}`}>
      <div className="max-w-6xl mx-auto px-4 py-6">
        {/* Fast Header */}
        <div className="mb-6">
          <div className="flex items-center justify-between mb-4">
            <h1 className={`text-2xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              Security Reviews ({(currentPage - 1) * pageSize + 1}-{Math.min(currentPage * pageSize, totalCount)} of {totalCount})
            </h1>
            <button 
              onClick={handleRefresh}
              className={`flex items-center px-4 py-2 text-sm font-medium rounded-lg border transition-all duration-200 hover:shadow-md ${
                darkMode 
                  ? 'bg-blue-600 text-white hover:bg-blue-700 border-blue-600' 
                  : 'bg-blue-600 text-white hover:bg-blue-700 border-blue-600'
              }`}
            >
              <ArrowPathIcon className="h-4 w-4 mr-2" />
              Refresh
            </button>
          </div>

          {/* Fast Stats */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
            <div className={`p-3 rounded-lg border ${
              darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
            }`}>
              <p className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Total</p>
              <p className={`text-lg font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>{stats.total}</p>
            </div>
            <div className={`p-3 rounded-lg border ${
              darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
            }`}>
              <p className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Critical</p>
              <p className={`text-lg font-bold ${darkMode ? 'text-red-400' : 'text-red-600'}`}>{stats.critical}</p>
            </div>
            <div className={`p-3 rounded-lg border ${
              darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
            }`}>
              <p className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>High</p>
              <p className={`text-lg font-bold ${darkMode ? 'text-yellow-400' : 'text-yellow-600'}`}>{stats.high}</p>
            </div>
            <div className={`p-3 rounded-lg border ${
              darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
            }`}>
              <p className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Avg Confidence</p>
              <p className={`text-lg font-bold ${darkMode ? 'text-green-400' : 'text-green-600'}`}>{stats.avgConfidence}%</p>
            </div>
          </div>

          {/* Fast Search */}
          <div className={`p-3 rounded-lg border ${
            darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
          }`}>
            <div className="flex gap-2">
              <div className="relative flex-1">
                <MagnifyingGlassIcon className={`absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 ${
                  darkMode ? 'text-gray-500' : 'text-gray-400'
                }`} />
                <input
                  type="text"
                  placeholder="Search..."
                  value={searchQuery}
                  onChange={handleSearchChange}
                  className={`w-full pl-9 pr-3 py-2 rounded-lg border text-sm ${
                    darkMode 
                      ? 'bg-gray-700 border-gray-600 text-white placeholder-gray-400' 
                      : 'bg-white border-gray-300 text-gray-900 placeholder-gray-500'
                  }`}
                />
              </div>
              <select
                value={filterPriority}
                onChange={handleFilterChange}
                className={`px-3 py-2 rounded-lg border text-sm ${
                  darkMode ? 'bg-gray-700 border-gray-600 text-white' : 'bg-white border-gray-300 text-gray-900'
                }`}
              >
                <option value="all">All</option>
                <option value="P0">P0</option>
                <option value="P1">P1</option>
                <option value="P2">P2</option>
                <option value="P3">P3</option>
              </select>
              <select
                value={sortBy}
                onChange={handleSortChange}
                className={`px-3 py-2 rounded-lg border text-sm ${
                  darkMode ? 'bg-gray-700 border-gray-600 text-white' : 'bg-white border-gray-300 text-gray-900'
                }`}
              >
                <option value="date">Date</option>
                <option value="findings">Findings</option>
                <option value="confidence">Confidence</option>
              </select>
            </div>
          </div>
        </div>

        {/* Results */}
        {filteredAnalyses.length === 0 ? (
          <div className={`text-center py-12 rounded-lg border ${
            darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
          }`}>
            <DocumentTextIcon className={`h-12 w-12 mx-auto mb-4 ${
              darkMode ? 'text-gray-600' : 'text-gray-400'
            }`} />
            <h3 className={`text-lg font-semibold mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              No reviews found
            </h3>
            <p className={`${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
              {searchQuery || filterPriority !== 'all' 
                ? 'Try adjusting your search or filter criteria'
                : 'Upload a document and start your first security analysis'
              }
            </p>
          </div>
        ) : (
          <>
            {/* Pagination Info */}
            <div className={`mb-4 p-3 rounded-lg border ${
              darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
            }`}>
              <div className="flex items-center justify-between">
                <span className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>
                  {analyses.length < pageSize 
                    ? `Page ${currentPage}: Last ${analyses.length} reviews (of ${totalCount} total)`
                    : `Page ${currentPage}: ${analyses.length} reviews (of ${totalCount} total)`
                  }
                </span>
                <span className={`text-sm font-medium ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  {currentPage} of {Math.ceil(totalCount / pageSize)} pages
                </span>
              </div>
            </div>
            
            {/* Reviews List - One per row */}
            <div className="space-y-4">
              {paginatedAnalyses.map((analysis: Analysis) => (
                <AnalysisCard
                  key={analysis.analysis_id}
                  analysis={analysis}
                  darkMode={darkMode}
                  onAnalysisSelected={onAnalysisSelected}
                  onDeleteAnalysis={handleDeleteAnalysis}
                  deletingId={deletingId}
                />
              ))}
            </div>

            {/* Pagination Controls */}
            {Math.ceil(totalCount / pageSize) > 1 && (
              <div className={`mt-6 flex items-center justify-between p-3 rounded-lg border ${
                darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
              }`}>
                <div className="flex items-center space-x-2">
                  <button
                    onClick={() => handlePageChange(Math.max(1, currentPage - 1))}
                    disabled={currentPage === 1}
                    className={`px-3 py-1 rounded border text-sm ${
                      currentPage === 1 ? 'opacity-50 cursor-not-allowed' : ''
                    }`}
                  >
                    Previous
                  </button>
                  
                  <div className="flex items-center space-x-1">
                    {Array.from({ length: Math.min(5, Math.ceil(totalCount / pageSize)) }, (_, i) => {
                      let pageNum = i + 1
                      const totalPages = Math.ceil(totalCount / pageSize)
                      if (totalPages > 5 && currentPage > 3) {
                        pageNum = currentPage - 2 + i
                      }
                      if (pageNum > totalPages) pageNum = totalPages
                      
                      return (
                        <button
                          key={pageNum}
                          onClick={() => handlePageChange(pageNum)}
                          className={`px-3 py-1 rounded border text-sm ${
                            currentPage === pageNum
                              ? 'bg-blue-600 text-white border-blue-600'
                              : darkMode 
                                ? 'bg-gray-700 text-white border-gray-600' 
                                : 'bg-white text-gray-900 border-gray-300'
                          }`}
                        >
                          {pageNum}
                        </button>
                      )
                    })}
                  </div>
                  
                  <button
                    onClick={() => handlePageChange(Math.min(Math.ceil(totalCount / pageSize), currentPage + 1))}
                    disabled={currentPage === Math.ceil(totalCount / pageSize)}
                    className={`px-3 py-1 rounded border text-sm ${
                      currentPage === Math.ceil(totalCount / pageSize) ? 'opacity-50 cursor-not-allowed' : ''
                    }`}
                  >
                    Next
                  </button>
                </div>
                
                <span className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                  {totalCount} total reviews
                </span>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
