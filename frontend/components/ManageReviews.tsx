'use client'

import { useState, useEffect } from 'react'
import { Analysis } from '@/types'
import { TrashIcon, EyeIcon, DocumentTextIcon, CalendarIcon } from '@heroicons/react/24/outline'
import { formatToLocalDateTime } from '../lib/dateUtils'

interface ManageReviewsProps {
  darkMode: boolean
}

export default function ManageReviews({ darkMode }: ManageReviewsProps) {
  const [analyses, setAnalyses] = useState<Analysis[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedAnalysis, setSelectedAnalysis] = useState<Analysis | null>(null)
  const [deletingId, setDeletingId] = useState<string | null>(null)

  const apiBaseUrl = process.env.NEXT_PUBLIC_API_URL

  useEffect(() => {
    fetchAnalyses()
  }, [])

  const fetchAnalyses = async () => {
    try {
      setLoading(true)
      setError(null)
      
      if (!apiBaseUrl) {
        throw new Error('NEXT_PUBLIC_API_URL is not set')
      }

      const response = await fetch(`${apiBaseUrl}/api/analysis/analyses?skip=0&limit=20`)
      if (!response.ok) {
        throw new Error(`Failed to fetch analyses: ${response.statusText}`)
      }
      
      const data = await response.json()
      const parsedAnalyses = Array.isArray(data) ? data : (data.analyses || [])
      setAnalyses(parsedAnalyses)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch analyses')
      console.error('Error fetching analyses:', err)
    } finally {
      setLoading(false)
    }
  }

  const handleDeleteAnalysis = async (analysisId: string) => {
    if (!confirm('Are you sure you want to delete this security review? This action cannot be undone.')) {
      return
    }

    try {
      setDeletingId(analysisId)

      if (!apiBaseUrl) {
        throw new Error('NEXT_PUBLIC_API_URL is not set')
      }
      
      const response = await fetch(`${apiBaseUrl}/api/analysis/analyses/${analysisId}`, {
        method: 'DELETE',
        headers: {
          'Content-Type': 'application/json',
        },
      })

      if (!response.ok) {
        throw new Error(`Failed to delete analysis: ${response.statusText}`)
      }

      // Remove from local state
      setAnalyses(prev => prev.filter(analysis => analysis.analysis_id !== analysisId))
      
      // Clear selection if deleted analysis was selected
      if (selectedAnalysis?.analysis_id === analysisId) {
        setSelectedAnalysis(null)
      }
      
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete analysis')
      console.error('Error deleting analysis:', err)
    } finally {
      setDeletingId(null)
    }
  }

  
  const getSeverityColor = (severity: string) => {
    switch (severity) {
      case 'critical': return 'text-red-600 bg-red-50'
      case 'high': return 'text-orange-600 bg-orange-50'
      case 'medium': return 'text-yellow-600 bg-yellow-50'
      case 'low': return 'text-green-600 bg-green-50'
      default: return 'text-gray-600 bg-gray-50'
    }
  }

  const getPriorityColor = (priority: string) => {
    switch (priority) {
      case 'P0': return 'bg-red-100 text-red-800'
      case 'P1': return 'bg-orange-100 text-orange-800'
      case 'P2': return 'bg-yellow-100 text-yellow-800'
      case 'P3': return 'bg-blue-100 text-blue-800'
      default: return 'bg-gray-100 text-gray-800'
    }
  }

  if (loading) {
    return (
      <div className={`max-w-6xl mx-auto ${darkMode ? 'text-white' : 'text-gray-900'}`}>
        <div className="flex items-center justify-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
          <span className="ml-3">Loading security reviews...</span>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className={`max-w-6xl mx-auto ${darkMode ? 'text-white' : 'text-gray-900'}`}>
        <div className="bg-red-50 border border-red-200 rounded-md p-4">
          <div className="flex">
            <div className="flex-shrink-0">
              <svg className="h-5 w-5 text-red-400" viewBox="0 0 20 20" fill="currentColor">
                <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
              </svg>
            </div>
            <div className="ml-3">
              <p className="text-sm text-red-800">{error}</p>
              <button
                onClick={fetchAnalyses}
                className="mt-2 btn btn-error btn-sm"
              >
                Try Again
              </button>
            </div>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className={`max-w-6xl mx-auto ${darkMode ? 'text-white' : 'text-gray-900'}`}>
      <div className="mb-8">
        <h1 className="text-2xl font-bold mb-2">Manage Security Reviews</h1>
        <p className={`${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>
          View, manage, and delete your security analysis reviews.
        </p>
      </div>

      {analyses.length === 0 ? (
        <div className={`text-center py-12 ${darkMode ? 'bg-gray-800' : 'bg-white'} rounded-lg border ${darkMode ? 'border-gray-700' : 'border-gray-200'}`}>
          <DocumentTextIcon className="h-12 w-12 mx-auto text-gray-400 mb-4" />
          <h3 className={`text-lg font-medium mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            No Security Reviews Found
          </h3>
          <p className={`${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
            You haven't completed any security reviews yet. Upload a document and start your first analysis.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {analyses.map((analysis) => (
            <div
              key={analysis.analysis_id}
              className={`border rounded-lg p-6 transition-all hover:shadow-md ${
                darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
              } ${selectedAnalysis?.analysis_id === analysis.analysis_id ? 'ring-2 ring-primary-500' : ''}`}
            >
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center space-x-3 mb-3">
                    <h3 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                      Security Review
                    </h3>
                    <span className={`px-2 py-1 text-xs font-medium rounded ${getPriorityColor(analysis.findings[0]?.priority || 'P3')}`}>
                      {analysis.findings[0]?.priority || 'P3'}
                    </span>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
                    <div className="flex items-center space-x-2">
                      <CalendarIcon className="h-4 w-4 text-gray-400" />
                      <span className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>
                        {formatToLocalDateTime(analysis.timestamp)}
                      </span>
                    </div>
                    <div className="flex items-center space-x-2">
                      <EyeIcon className="h-4 w-4 text-gray-400" />
                      <span className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>
                        {analysis.findings.length} findings
                      </span>
                    </div>
                    <div className="flex items-center space-x-2">
                      <div className="h-4 w-4 text-gray-400">⚡</div>
                      <span className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>
                        {(analysis.confidence_score * 100).toFixed(0)}% confidence
                      </span>
                    </div>
                  </div>

                  {analysis.summary && typeof analysis.summary === 'object' && (
                    <div className={`mb-4 p-3 rounded-lg ${darkMode ? 'bg-gray-700' : 'bg-gray-50'}`}>
                      <p className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>
                        {analysis.summary.executive_summary}
                      </p>
                    </div>
                  )}

                  <div className="flex flex-wrap gap-2">
                    {analysis.findings.slice(0, 3).map((finding) => (
                      <span
                        key={finding.id}
                        className={`px-2 py-1 text-xs font-medium rounded ${getSeverityColor(finding.severity)}`}
                      >
                        {finding.severity.toUpperCase()}
                      </span>
                    ))}
                    {analysis.findings.length > 3 && (
                      <span className={`px-2 py-1 text-xs font-medium rounded ${darkMode ? 'bg-gray-700 text-gray-300' : 'bg-gray-100 text-gray-600'}`}>
                        +{analysis.findings.length - 3} more
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex space-x-2 ml-4">
                  <button
                    onClick={() => setSelectedAnalysis(analysis.analysis_id === selectedAnalysis?.analysis_id ? null : analysis)}
                    className={`btn btn-outline btn-sm`}
                    title="View details"
                  >
                    <EyeIcon className="h-4 w-4" />
                  </button>
                  <button
                    onClick={() => handleDeleteAnalysis(analysis.analysis_id)}
                    disabled={deletingId === analysis.analysis_id}
                    className={`btn btn-error btn-sm ${deletingId === analysis.analysis_id ? 'opacity-50 cursor-not-allowed' : ''}`}
                    title="Delete review"
                  >
                    {deletingId === analysis.analysis_id ? (
                      <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white"></div>
                    ) : (
                      <TrashIcon className="h-4 w-4" />
                    )}
                  </button>
                </div>
              </div>

              {/* Expanded Details */}
              {selectedAnalysis?.analysis_id === analysis.analysis_id && (
                <div className={`mt-6 pt-6 border-t ${darkMode ? 'border-gray-700' : 'border-gray-200'}`}>
                  <h4 className={`text-lg font-semibold mb-4 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    Review Details
                  </h4>
                  
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    {/* Components */}
                    <div>
                      <h5 className={`font-medium mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                        System Components ({analysis.components.length})
                      </h5>
                      <ul className={`space-y-1 ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>
                        {analysis.components.map((component, idx) => (
                          <li key={idx} className="text-sm">
                            • {component.name} ({component.type})
                          </li>
                        ))}
                      </ul>
                    </div>

                    {/* Threats */}
                    <div>
                      <h5 className={`font-medium mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                        Threats ({analysis.threats.length})
                      </h5>
                      <ul className={`space-y-1 ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>
                        {analysis.threats.map((threat, idx) => (
                          <li key={idx} className="text-sm">
                            • {threat.category}: {threat.description}
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>

                  {/* Findings */}
                  <div className="mt-6">
                    <h5 className={`font-medium mb-3 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                      Security Findings ({analysis.findings.length})
                    </h5>
                    <div className="space-y-3">
                      {analysis.findings.map((finding) => (
                        <div
                          key={finding.id}
                          className={`p-3 rounded-lg border ${darkMode ? 'bg-gray-700 border-gray-600' : 'bg-gray-50 border-gray-200'}`}
                        >
                          <div className="flex items-start justify-between">
                            <div className="flex-1">
                              <div className="flex items-center space-x-2 mb-2">
                                <h6 className={`font-medium ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                                  {finding.title}
                                </h6>
                                <span className={`px-2 py-1 text-xs font-medium rounded ${getSeverityColor(finding.severity)}`}>
                                  {finding.severity.toUpperCase()}
                                </span>
                                <span className={`px-2 py-1 text-xs font-medium rounded ${getPriorityColor(finding.priority)}`}>
                                  {finding.priority}
                                </span>
                              </div>
                              <p className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-600'} mb-2`}>
                                {finding.description}
                              </p>
                              {finding.recommendation && (
                                <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                                  <strong>Recommendation:</strong> {finding.recommendation}
                                </p>
                              )}
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
