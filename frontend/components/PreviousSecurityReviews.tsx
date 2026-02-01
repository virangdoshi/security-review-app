'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { Analysis } from '@/types'
import { CheckCircleIcon, ClockIcon, ExclamationTriangleIcon, ShieldCheckIcon } from '@heroicons/react/24/outline'
import { formatToLocalDateTime } from '../lib/dateUtils'
import DiagramViewer from './DiagramViewer'

interface PreviousSecurityReviewsProps {
  darkMode: boolean
  onAnalysisSelected: (analysis: Analysis) => void
}

export default function PreviousSecurityReviews({ darkMode, onAnalysisSelected }: PreviousSecurityReviewsProps) {
  const [analyses, setAnalyses] = useState<Analysis[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [expandedDiagrams, setExpandedDiagrams] = useState<{[key: string]: boolean}>({})

  const loadAnalyses = async () => {
    setIsLoading(true)
    setError(null)

    try {
      const resp = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/analysis/analyses?skip=0&limit=50`)
      if (!resp.ok) {
        throw new Error(`Failed to load reviews: ${resp.status} ${resp.statusText}`)
      }
      const data: Analysis[] = await resp.json()
      setAnalyses(data)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load reviews')
    } finally {
      setIsLoading(false)
    }
  }

  const openAnalysis = async (analysisId: string) => {
    setIsLoading(true)
    setError(null)

    try {
      const resp = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/analysis/analyze/${analysisId}`)
      if (!resp.ok) {
        throw new Error(`Failed to load review: ${resp.status} ${resp.statusText}`)
      }
      const analysis: Analysis = await resp.json()
      onAnalysisSelected(analysis)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to open review')
    } finally {
      setIsLoading(false)
    }
  }

  const getStatusIcon = (analysis: Analysis) => {
    if (analysis.findings.some(f => f.priority === 'P0' || f.severity === 'critical')) {
      return <ExclamationTriangleIcon className="h-5 w-5 text-red-500" />
    } else if (analysis.findings.some(f => f.priority === 'P1' || f.severity === 'high')) {
      return <ClockIcon className="h-5 w-5 text-yellow-500" />
    } else {
      return <CheckCircleIcon className="h-5 w-5 text-green-500" />
    }
  }

  const calculateRiskScore = (analysis: Analysis) => {
    if (!analysis?.findings) return 0;
    const criticalCount = analysis.findings.filter(f => f.severity === 'critical').length;
    const highCount = analysis.findings.filter(f => f.severity === 'high').length;
    const mediumCount = analysis.findings.filter(f => f.severity === 'medium').length;
    
    // Weighted score calculation
    const score = Math.min(10, (criticalCount * 3 + highCount * 2 + mediumCount * 1) / 2);
    return parseFloat(score.toFixed(1));
  }

  const getComplianceStatus = (analysis: Analysis) => {
    const criticalFindings = analysis.findings.filter(f => f.severity === 'critical').length || 0;
    return criticalFindings === 0 ? 'PASS' : 'FAIL';
  }

  const toggleDiagramExpansion = (analysisId: string) => {
    setExpandedDiagrams(prev => ({
      ...prev,
      [analysisId]: !prev[analysisId]
    }))
  }

  const getStatusColor = (analysis: Analysis) => {
    if (analysis.findings.some(f => f.priority === 'P0' || f.severity === 'critical')) {
      return darkMode ? 'border-red-800 bg-red-900/20' : 'border-red-200 bg-red-50'
    } else if (analysis.findings.some(f => f.priority === 'P1' || f.severity === 'high')) {
      return darkMode ? 'border-yellow-800 bg-yellow-900/20' : 'border-yellow-200 bg-yellow-50'
    } else {
      return darkMode ? 'border-green-800 bg-green-900/20' : 'border-green-200 bg-green-50'
    }
  }

  useEffect(() => {
    loadAnalyses()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <div className="max-w-5xl mx-auto">
      <div className={`${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'} rounded-lg shadow-sm border p-6`}>
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>Previous Security Reviews</h2>
            <p className={`text-sm mt-1 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
              Browse saved security review results and reopen them for chat and follow-up.
            </p>
          </div>
          <button
            onClick={loadAnalyses}
            disabled={isLoading}
            className="btn btn-outline"
          >
            Refresh
          </button>
        </div>

        {error && (
          <div className="mt-4 p-3 rounded border border-red-200 bg-red-50 text-red-800 text-sm">
            {error}
          </div>
        )}

        {isLoading && (
          <div className={`mt-6 text-sm ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>
            Loading...
          </div>
        )}

        {!isLoading && analyses.length === 0 && !error && (
          <div className={`mt-6 text-sm ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>
            No previous reviews found.
          </div>
        )}

        {!isLoading && analyses.length > 0 && (
          <div className="mt-6 space-y-4">
            {analyses.map((analysis, index) => (
              <div
                key={analysis.analysis_id}
                className={`mb-4 p-4 rounded-lg ${darkMode ? 'bg-gray-700 border-gray-600' : 'bg-gray-50 border-gray-200'} border`}
              >
                <div className="flex items-center justify-between mb-2">
                  <span className={`text-sm font-medium ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>
                    Review #{index + 1}
                  </span>
                  <span className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                    {formatToLocalDateTime(analysis.timestamp)}
                  </span>
                </div>
                <div className="grid grid-cols-5 gap-2 mb-2">
                  <div className={`text-center p-2 rounded ${darkMode ? 'bg-gray-600' : 'bg-white'}`}>
                    <div className={`text-lg font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                      {analysis.components?.length || 0}
                    </div>
                    <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>Components</div>
                  </div>
                  <div className={`text-center p-2 rounded ${darkMode ? 'bg-gray-600' : 'bg-white'}`}>
                    <div className={`text-lg font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                      {analysis.threats?.length || 0}
                    </div>
                    <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>Threats</div>
                  </div>
                  <div className={`text-center p-2 rounded ${darkMode ? 'bg-gray-600' : 'bg-white'}`}>
                    <div className={`text-lg font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                      {analysis.findings?.length || 0}
                    </div>
                    <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>Findings</div>
                  </div>
                  <div className={`text-center p-2 rounded ${darkMode ? 'bg-gray-600' : 'bg-white'}`}>
                    <div className={`text-lg font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                      {analysis.confidence_score ? `${Math.round(analysis.confidence_score * 100)}%` : '-'}
                    </div>
                    <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>Confidence</div>
                  </div>
                  <div className={`text-center p-2 rounded ${darkMode ? 'bg-gray-600' : 'bg-white'}`}>
                    <div className={`text-lg font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                      {analysis.duration_seconds ? `${analysis.duration_seconds.toFixed(1)}s` : '-'}
                    </div>
                    <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>Duration</div>
                  </div>
                </div>
                <p className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-600'} mb-2`}>
                  {analysis.summary ? 
                    (typeof analysis.summary === 'string' ? 
                      ((analysis.summary as string).length > 100 ? 
                        `${(analysis.summary as string).substring(0, 100)}...` : 
                        analysis.summary as string
                      ) :
                      (analysis.summary.executive_summary ? 
                        (analysis.summary.executive_summary.length > 100 ? 
                          `${analysis.summary.executive_summary.substring(0, 100)}...` : 
                          analysis.summary.executive_summary
                        ) : 'No executive summary available'
                      )
                    ) : 
                    'No summary available'
                  }
                </p>
                <div className="flex items-center justify-between">
                  <div className="flex gap-2">
                    <span className="px-2 py-1 text-xs rounded bg-red-500 text-white">
                      {analysis.findings?.filter(f => f.priority === 'P0').length || 0}
                    </span>
                    <span className="px-2 py-1 text-xs rounded bg-yellow-500 text-white">
                      {analysis.findings?.filter(f => f.priority === 'P1').length || 0}
                    </span>
                    <span className="px-2 py-1 text-xs rounded bg-green-500 text-white">
                      {analysis.findings?.filter(f => f.priority === 'P2').length || 0}
                    </span>
                    <span className={`px-2 py-1 text-xs rounded ${getComplianceStatus(analysis) === 'PASS' ? 'bg-green-500' : 'bg-red-500'} text-white`}>
                      {getComplianceStatus(analysis)}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    {analysis.duration_seconds && (
                      <span className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'} flex items-center gap-1`}>
                        <ClockIcon className="h-3 w-3" />
                        {analysis.duration_seconds.toFixed(1)}s
                      </span>
                    )}
                    <Link 
                      href={`/review/${analysis.analysis_id}`}
                      className={`text-xs px-3 py-1 rounded ${darkMode ? 'bg-primary-600 hover:bg-primary-700' : 'bg-primary-500 hover:bg-primary-600'} text-white`}
                    >
                      View Details
                    </Link>
                  </div>
                </div>

                {/* Architecture Diagram Preview */}
                {(analysis as any)?.diagram && (
                  <div className={`mt-3 p-2 rounded border ${darkMode ? 'bg-gray-700/50 border-gray-600' : 'bg-gray-50 border-gray-200'}`}>
                    <div className="flex items-center justify-between mb-1">
                      <div className="flex items-center gap-2">
                        <ShieldCheckIcon className={`h-3 w-3 ${darkMode ? 'text-purple-400' : 'text-purple-600'}`} />
                        <span className={`text-xs font-medium ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                          Architecture
                        </span>
                      </div>
                      <button
                        onClick={() => toggleDiagramExpansion(analysis.analysis_id)}
                        className={`text-xs px-1 py-0.5 rounded ${darkMode ? 'bg-purple-900/50 text-purple-300 hover:bg-purple-900/70' : 'bg-purple-100 text-purple-700 hover:bg-purple-200'} transition-colors`}
                      >
                        {expandedDiagrams[analysis.analysis_id] ? 'Hide' : 'Show'}
                      </button>
                    </div>
                    {expandedDiagrams[analysis.analysis_id] && (
                      <div className="mt-2">
                        <DiagramViewer 
                          diagramCode={(analysis as any).diagram} 
                          darkMode={darkMode} 
                        />
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
