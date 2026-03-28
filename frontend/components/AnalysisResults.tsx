'use client'

import { useState, useEffect, useRef } from 'react'
import { Document, Analysis } from '@/types'
import { PlayIcon, CheckCircleIcon, ClockIcon } from '@heroicons/react/24/outline'
import ExportOptions from './ExportOptions'
import ConfluenceSaveOptions from './ConfluenceSaveOptions'
import JiraTicketOptions from './JiraTicketOptions'
import ReportView from './ReportView'
import EnhancedRawOutputViewer from './EnhancedRawOutputViewer'

interface AnalysisResultsProps {
  document: Document
  /** When set (e.g. after upload auto-analysis), poll this run instead of starting a second analysis */
  existingAnalysisId?: string | null
  onAnalysisCompleted: (analysis: Analysis) => void
  darkMode?: boolean
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export default function AnalysisResults({
  document,
  existingAnalysisId,
  onAnalysisCompleted,
  darkMode = false,
}: AnalysisResultsProps) {
  const [analyzing, setAnalyzing] = useState(() => !!existingAnalysisId?.trim())
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [progress, setProgress] = useState(0)
  const [showExportOptions, setShowExportOptions] = useState(false)
  const [showConfluenceOptions, setShowConfluenceOptions] = useState(false)
  const [showJiraOptions, setShowJiraOptions] = useState(false)
  const [showDetailedView, setShowDetailedView] = useState(false)
  const [showRawOutput, setShowRawOutput] = useState(false)
  const isAnalyzingRef = useRef(false)
  const pollCleanupRef = useRef<(() => void) | null>(null)
  const onAnalysisCompletedRef = useRef(onAnalysisCompleted)
  useEffect(() => {
    onAnalysisCompletedRef.current = onAnalysisCompleted
  }, [onAnalysisCompleted])

  useEffect(() => {
    isAnalyzingRef.current = analyzing
  }, [analyzing])

  const stopPolling = () => {
    pollCleanupRef.current?.()
    pollCleanupRef.current = null
  }

  const scheduleStatusPolling = (analysisId: string) => {
    stopPolling()
    let pollCount = 0
    const pollInterval = setInterval(async () => {
      try {
        pollCount += 1
        setProgress((prev) => Math.max(prev, Math.min(90, pollCount * 8)))

        const statusResponse = await fetch(`${API_BASE}/api/analysis/analyze/${analysisId}/status`)
        if (!statusResponse.ok) {
          throw new Error('Status check failed')
        }

        const status = await statusResponse.json()
        const st = String(status.status ?? '').toLowerCase()
        if (typeof status.progress === 'number' && !Number.isNaN(status.progress)) {
          setProgress(Math.min(99, status.progress))
        }

        if (st === 'failed') {
          stopPolling()
          setError(typeof status.message === 'string' ? status.message : 'Analysis failed')
          setAnalyzing(false)
          return
        }

        if (st === 'completed') {
          stopPolling()
          const finalResponse = await fetch(`${API_BASE}/api/analysis/analyze/${analysisId}`)
          if (!finalResponse.ok) {
            throw new Error('Failed to get analysis results')
          }
          const finalAnalysis: Analysis = await finalResponse.json()
          setAnalysis(finalAnalysis)
          setAnalyzing(false)
          onAnalysisCompletedRef.current(finalAnalysis)
        }
      } catch (err) {
        console.error('Analysis poll error:', err)
        stopPolling()
        setError(err instanceof Error ? err.message : 'Analysis failed')
        setAnalyzing(false)
      }
    }, 2000)

    const timeoutId = setTimeout(() => {
      clearInterval(pollInterval)
      if (isAnalyzingRef.current) {
        setError('Analysis timed out')
        setAnalyzing(false)
      }
    }, 120000)

    const cleanup = () => {
      clearInterval(pollInterval)
      clearTimeout(timeoutId)
    }
    pollCleanupRef.current = cleanup
    return cleanup
  }

  useEffect(() => {
    const aid = existingAnalysisId?.trim()
    if (!aid) return

    setAnalyzing(true)
    setError(null)
    setProgress(0)
    const cleanup = scheduleStatusPolling(aid)
    return () => {
      cleanup()
      pollCleanupRef.current = null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only follow analysis id from URL when it appears
  }, [existingAnalysisId])

  const startAnalysis = async () => {
    stopPolling()
    setAnalyzing(true)
    setError(null)
    setProgress(0)

    try {
      const response = await fetch(`${API_BASE}/api/analysis/analyze`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          document_id: document.id,
          analysis_type: 'security_review',
          options: {},
        }),
      })

      if (!response.ok) {
        throw new Error(`Analysis failed to start: ${response.status} ${response.statusText}`)
      }

      const initialAnalysis: Analysis = await response.json()
      setAnalysis(initialAnalysis)
      scheduleStatusPolling(initialAnalysis.analysis_id)
    } catch (err) {
      console.error('Analysis start error:', err)
      setError(err instanceof Error ? err.message : 'Analysis failed')
      setAnalyzing(false)
    }
  }

  // Show detailed analysis view when toggled
  if (analysis && !analyzing && showDetailedView) {
    return (
      <div>
        <div className="mb-4 max-w-7xl mx-auto px-4">
          <button
            onClick={() => setShowDetailedView(false)}
            className="px-4 py-2 rounded-lg border border-slate-300 hover:bg-slate-100 transition-colors"
          >
            ← Back to Summary
          </button>
        </div>
        <ReportView analysis={analysis} darkMode={darkMode} />
      </div>
    )
  }

  if (analysis && !analyzing) {
    return (
      <div className="max-w-4xl mx-auto">
        <div className="card relative">
          <div className="card-body text-left">
            {/* Duration Display - Top Right - Only when complete */}
            {analysis.duration_seconds && !analyzing && (
              <div className="absolute top-2 right-2 text-[10px] text-gray-400 flex items-center space-x-1">
                <ClockIcon className="h-2.5 w-2.5" />
                <span>{analysis.duration_seconds.toFixed(1)}s</span>
              </div>
            )}
            
            <CheckCircleIcon className="h-16 w-16 text-success-500 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">
              Security Analysis Complete
            </h3>
            <div className="bg-gray-50 rounded-lg p-4 mb-4">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-left">
                <div>
                  <div className="text-2xl font-bold text-primary-600">{analysis.components.length}</div>
                  <div className="text-sm text-gray-500">Components</div>
                </div>
                <div>
                  <div className="text-2xl font-bold text-warning-600">{analysis.threats.length}</div>
                  <div className="text-sm text-gray-500">Threats</div>
                </div>
                <div>
                  <div className="text-2xl font-bold text-error-600">{analysis.findings.length}</div>
                  <div className="text-sm text-gray-500">Findings</div>
                </div>
                <div>
                  <div className="text-2xl font-bold text-success-600">
                    {(analysis.confidence_score * 100).toFixed(0)}%
                  </div>
                  <div className="text-sm text-gray-500">Confidence</div>
                </div>
              </div>
            </div>
            <p className="text-sm text-gray-600 mb-4">
              {analysis.summary.executive_summary}
            </p>
            <div className="flex justify-center space-x-4 mb-4">
              <button
                onClick={() => setShowExportOptions(!showExportOptions)}
                className="btn btn-outline"
              >
                Export Report
              </button>
              <button
                onClick={() => setShowConfluenceOptions(!showConfluenceOptions)}
                className="btn btn-outline"
              >
                Save to Confluence
              </button>
              <button
                onClick={() => setShowJiraOptions(!showJiraOptions)}
                className="btn btn-outline"
              >
                Create Jira Tickets
              </button>
              <button
                onClick={() => setShowDetailedView(!showDetailedView)}
                className="btn btn-outline"
              >
                {showDetailedView ? 'Show Summary' : 'Detailed Analysis'}
              </button>
              <button
                onClick={() => setShowRawOutput(!showRawOutput)}
                className="btn btn-outline"
              >
                {showRawOutput ? 'Hide Raw Output' : 'Enhanced Raw Output'}
              </button>
              <button
                onClick={() => onAnalysisCompleted(analysis)}
                className="btn btn-primary"
              >
                Continue to Chat
              </button>
            </div>
            <p className="text-sm text-gray-600">
              {showExportOptions || showConfluenceOptions || showJiraOptions ? 'Customize your action below' : showDetailedView ? 'Viewing detailed analysis - toggle back for summary view' : showRawOutput ? 'Viewing raw LLM output - toggle back for summary view' : 'Proceed to the Chat & Follow-up tab to ask questions and explore the results.'}
            </p>
            
            {/* Export Options */}
            {showExportOptions && (
              <div className="mt-6 p-6 bg-gray-50 rounded-lg">
                <ExportOptions 
                  analysis={analysis} 
                  onExportComplete={() => setShowExportOptions(false)}
                />
              </div>
            )}
            
            {/* Confluence Save Options */}
            {showConfluenceOptions && (
              <div className="mt-6 p-6 bg-gray-50 rounded-lg">
                <ConfluenceSaveOptions 
                  analysis={analysis} 
                  onSaveComplete={() => setShowConfluenceOptions(false)}
                />
              </div>
            )}
            
            {/* Jira Ticket Options */}
            {showJiraOptions && (
              <div className="mt-6 p-6 bg-gray-50 rounded-lg">
                <JiraTicketOptions 
                  analysis={analysis} 
                  onTicketsCreated={() => setShowJiraOptions(false)}
                />
              </div>
            )}
            
            {/* Enhanced Raw LLM Output */}
            {showRawOutput && (
              <div className="mt-6 p-6 bg-gray-50 rounded-lg">
                <EnhancedRawOutputViewer analysis={analysis} darkMode={darkMode} />
              </div>
            )}
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="max-w-2xl mx-auto">
      <div className="text-left mb-8">
        <h2 className="text-2xl font-bold text-gray-900 mb-4">
          Security Analysis
        </h2>
        <div className="bg-gray-50 rounded-lg p-4 mb-6">
          <div className="flex items-center justify-center space-x-2">
            <div className="flex-1 max-w-xs">
              <div className="text-sm font-medium text-gray-900 truncate">
                {document.filename || document.title || 'Document'}
              </div>
              <div className="text-sm text-gray-500">
                {document.size_bytes ? `${(document.size_bytes / 1024 / 1024).toFixed(2)} MB` : 'Size unknown'}
              </div>
            </div>
          </div>
        </div>
      </div>

      {!analyzing ? (
        <div className="text-left">
          <button
            onClick={startAnalysis}
            className="btn btn-primary btn-lg"
          >
            <PlayIcon className="h-5 w-5 mr-2" />
            Start Security Analysis
          </button>
          
          <div className="mt-8 bg-blue-50 border border-blue-200 rounded-lg p-4">
            <h4 className="text-sm font-medium text-blue-900 mb-2">What the analysis will check:</h4>
            <ul className="text-sm text-blue-700 space-y-1">
              <li>• System components and architecture</li>
              <li>• Security controls and mechanisms</li>
              <li>• Threat modeling using STRIDE framework</li>
              <li>• Compliance with security policies</li>
              <li>• Missing security requirements</li>
            </ul>
          </div>
        </div>
      ) : (
        <div className="text-left">
          <div className="space-y-6">
            <div className="animate-spin rounded-full h-16 w-16 border-b-2 border-primary-600 mx-auto"></div>
            
            <div>
              <h3 className="text-lg font-medium text-gray-900 mb-2">
                Security review in progress...
              </h3>
              <p className="text-gray-600">
                This may take up to a few minutes depending on document complexity.
              </p>
            </div>

            <div className="w-full bg-gray-200 rounded-full h-2">
              <div
                className="bg-primary-600 h-2 rounded-full transition-all duration-500 ease-out"
                style={{ width: `${progress}%` }}
              ></div>
            </div>

            <div className="text-sm text-gray-500">
              {progress < 20 && "Extracting document content..."}
              {progress >= 20 && progress < 40 && "Identifying system components..."}
              {progress >= 40 && progress < 60 && "Performing threat modeling..."}
              {progress >= 60 && progress < 80 && "Analyzing security requirements..."}
              {progress >= 80 && "Generating findings and recommendations..."}
            </div>
          </div>
        </div>
      )}

      {error && (
        <div className="mt-6 p-4 bg-error-50 border border-error-200 rounded-md">
          <div className="flex">
            <div className="flex-shrink-0">
              <svg className="h-5 w-5 text-error-400" viewBox="0 0 20 20" fill="currentColor">
                <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
              </svg>
            </div>
            <div className="ml-3">
              <p className="text-sm text-error-800">{error}</p>
              <button
                onClick={startAnalysis}
                className="mt-2 btn btn-error btn-sm"
              >
                Try Again
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
