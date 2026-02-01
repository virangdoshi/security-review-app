'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { Analysis } from '@/types'
import { CheckCircleIcon, ClockIcon, ExclamationTriangleIcon } from '@heroicons/react/24/outline'
import { formatToLocalDate, formatToLocalTime } from '../lib/dateUtils'

interface RecentReviewsProps {
  darkMode: boolean
  onAnalysisSelected: (analysis: Analysis) => void
}

export default function RecentReviews({ darkMode, onAnalysisSelected }: RecentReviewsProps) {
  const [analyses, setAnalyses] = useState<Analysis[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadRecentAnalyses = async () => {
    setIsLoading(true)
    setError(null)

    try {
      const resp = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/analysis/analyses?skip=0&limit=3`)
      if (!resp.ok) {
        throw new Error(`Failed to load recent reviews: ${resp.status} ${resp.statusText}`)
      }
      const data: Analysis[] = await resp.json()
      // Sort by timestamp descending to get most recent
      const sorted = data.sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
      setAnalyses(sorted)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load recent reviews')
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
      return <ExclamationTriangleIcon className="h-4 w-4 text-red-500" />
    } else if (analysis.findings.some(f => f.priority === 'P1' || f.severity === 'high')) {
      return <ClockIcon className="h-4 w-4 text-yellow-500" />
    } else {
      return <CheckCircleIcon className="h-4 w-4 text-green-500" />
    }
  }

  const getStatusColor = (analysis: Analysis) => {
    if (analysis.findings.some(f => f.priority === 'P0' || f.severity === 'critical')) {
      return darkMode ? 'border-red-700 bg-red-900/10' : 'border-red-200 bg-red-50/50'
    } else if (analysis.findings.some(f => f.priority === 'P1' || f.severity === 'high')) {
      return darkMode ? 'border-yellow-700 bg-yellow-900/10' : 'border-yellow-200 bg-yellow-50/50'
    } else {
      return darkMode ? 'border-green-700 bg-green-900/10' : 'border-green-200 bg-green-50/50'
    }
  }

  useEffect(() => {
    loadRecentAnalyses()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  if (isLoading) {
    return (
      <div className="text-center py-4">
        <div className="inline-flex items-center gap-2">
          <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-primary-600"></div>
          <span className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Loading recent reviews...</span>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className={`p-3 rounded border ${darkMode ? 'border-red-800 bg-red-900/20' : 'border-red-200 bg-red-50'} text-red-800 text-sm`}>
        {error}
      </div>
    )
  }

  if (analyses.length === 0) {
    return (
      <div className={`text-center py-8 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
        <div className="text-sm">No recent reviews found</div>
        <div className="text-xs mt-1">Complete an analysis to see it here</div>
      </div>
    )
  }

  return (
    <div className="space-y-3">
      {analyses.map((analysis) => (
        <button
          key={analysis.analysis_id}
          onClick={() => openAnalysis(analysis.analysis_id)}
          className={`w-full text-left p-3 rounded-lg border transition-all hover:shadow-md ${darkMode ? 'hover:bg-gray-700' : 'hover:bg-gray-50'} ${getStatusColor(analysis)}`}
        >
          <div className="flex items-start gap-3">
            <div className="flex-shrink-0 mt-1">
              {getStatusIcon(analysis)}
            </div>
            
            <div className="flex-1 min-w-0">
              <div className="flex items-center justify-between gap-2 mb-1">
                <div className={`text-sm font-medium ${darkMode ? 'text-white' : 'text-gray-900'} truncate`}>
                  {formatToLocalDate(analysis.timestamp)} · {formatToLocalTime(analysis.timestamp)}
                </div>
                <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                  {analysis.findings.length} findings
                </div>
              </div>
              
              {/* Compact Metrics */}
              <div className={`grid grid-cols-4 gap-1 mb-2 p-2 rounded ${darkMode ? 'bg-gray-800/30' : 'bg-gray-100/50'}`}>
                <div className="text-center">
                  <div className={`text-sm font-bold ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                    {analysis.components.length}
                  </div>
                  <div className={`text-xs ${darkMode ? 'text-gray-500' : 'text-gray-500'}`}>
                    Components
                  </div>
                </div>
                <div className="text-center">
                  <div className={`text-sm font-bold ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                    {analysis.threats.length}
                  </div>
                  <div className={`text-xs ${darkMode ? 'text-gray-500' : 'text-gray-500'}`}>
                    Threats
                  </div>
                </div>
                <div className="text-center">
                  <div className={`text-sm font-bold ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                    {analysis.findings.length}
                  </div>
                  <div className={`text-xs ${darkMode ? 'text-gray-500' : 'text-gray-500'}`}>
                    Findings
                  </div>
                </div>
                <div className="text-center">
                  <div className={`text-sm font-bold ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                    {(analysis.confidence_score * 100).toFixed(0)}%
                  </div>
                  <div className={`text-xs ${darkMode ? 'text-gray-500' : 'text-gray-500'}`}>
                    Confidence
                  </div>
                </div>
              </div>
              
              {/* Summary */}
              <div className={`text-xs ${darkMode ? 'text-gray-300' : 'text-gray-700'} line-clamp-2`}>
                {typeof analysis.summary === 'string' ? analysis.summary : analysis.summary?.executive_summary || 'No summary available'}
              </div>
              
              {/* Priority Breakdown */}
              <div className={`flex gap-2 text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                <span>
                  {analysis.findings.filter(f => f.priority === 'P0' || f.severity === 'critical').length} Critical
                </span>
                <span>•</span>
                <span>
                  {analysis.findings.filter(f => f.priority === 'P1' || f.severity === 'high').length} High
                </span>
                <span>•</span>
                <span>
                  {analysis.findings.filter(f => f.priority === 'P2' || f.severity === 'medium').length} Medium
                </span>
              </div>
            </div>
          </div>
        </button>
      ))}
    </div>
  )
}
