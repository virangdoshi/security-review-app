'use client'

import { useEffect, useRef, useState } from 'react'
import { Document, Analysis } from '@/types'
import {
  CheckCircleIcon,
  ClockIcon,
  ArrowLeftIcon,
  ExclamationTriangleIcon,
} from '@heroicons/react/24/outline'

/** Avoid double POST /analyze under React Strict Mode remounts; keep analysis id to resume poll. */
const autoStartedRuns = new Map<string, { analysisId: string } | 'pending'>()
import ExportOptions from './ExportOptions'
import ConfluenceSaveOptions from './ConfluenceSaveOptions'
import NotionSaveOptions from './NotionSaveOptions'
import JiraTicketOptions from './JiraTicketOptions'
import ReportView from './ReportView'
import EnhancedRawOutputViewer from './EnhancedRawOutputViewer'
import { apiClient } from '@/lib/apiClient'
import AnalysisStatusPanel, { AnalysisLiveStatus } from './AnalysisStatusPanel'

interface AnalysisResultsProps {
  document: Document
  /** When set (e.g. after upload auto-analysis), poll this run instead of starting a second analysis. */
  existingAnalysisId?: string | null
  onAnalysisCompleted: (analysis: Analysis) => void
  /** Legacy prop kept for callsite compatibility. Styling is now token-driven. */
  darkMode?: boolean
}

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
  const [liveStatus, setLiveStatus] = useState<AnalysisLiveStatus | null>(null)
  const [showExportOptions, setShowExportOptions] = useState(false)
  const [showConfluenceOptions, setShowConfluenceOptions] = useState(false)
  const [showNotionOptions, setShowNotionOptions] = useState(false)
  const [showJiraOptions, setShowJiraOptions] = useState(false)
  const [showDetailedView, setShowDetailedView] = useState(false)
  const [showRawOutput, setShowRawOutput] = useState(false)

  const isAnalyzingRef = useRef(false)
  const pollCleanupRef = useRef<(() => void) | null>(null)
  const onAnalysisCompletedRef = useRef(onAnalysisCompleted)
  // Align with backend analysis timeout (5 min) + small buffer
  const CLIENT_POLL_TIMEOUT_MS = 330_000
  const MAX_TRANSIENT_POLL_FAILURES = 5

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
    let transientFailures = 0
    let inFlight = false
    let stopped = false

    const failRun = (message: string) => {
      if (stopped) return
      stopped = true
      stopPolling()
      setAnalysis(null)
      setError(message)
      setAnalyzing(false)
    }

    const pollOnce = async () => {
      if (stopped || inFlight) return
      inFlight = true
      try {
        pollCount += 1
        setProgress((prev) => Math.max(prev, Math.min(90, pollCount * 8)))

        const statusResponse = await apiClient(`/api/analysis/analyze/${analysisId}/status`)
        if (!statusResponse.ok) {
          if (statusResponse.status === 401 || statusResponse.status === 403) {
            failRun('Session expired. Please sign in again.')
            return
          }
          transientFailures += 1
          if (transientFailures >= MAX_TRANSIENT_POLL_FAILURES) {
            failRun('Status check failed repeatedly. Please try again.')
          }
          return
        }
        transientFailures = 0

        const status = await statusResponse.json()
        const st = String(status.status ?? '').toLowerCase()
        const timing =
          status.timing && typeof status.timing === 'object' ? status.timing : {}
        setLiveStatus({
          status: st,
          message: typeof status.message === 'string' ? status.message : null,
          progress: typeof status.progress === 'number' ? status.progress : null,
          started_at: typeof status.started_at === 'string' ? status.started_at : null,
          completed_at:
            typeof status.completed_at === 'string' ? status.completed_at : null,
          elapsed_seconds:
            typeof timing.elapsed_seconds === 'number'
              ? timing.elapsed_seconds
              : null,
          findings_count:
            typeof status.findings_count === 'number'
              ? status.findings_count
              : null,
          components_count:
            typeof status.components_count === 'number'
              ? status.components_count
              : null,
          failure_reason:
            typeof status.failure_reason === 'string'
              ? status.failure_reason
              : null,
        })
        if (typeof status.progress === 'number' && !Number.isNaN(status.progress)) {
          setProgress(Math.min(99, status.progress))
        }

        if (st === 'failed') {
          failRun(
            typeof status.failure_reason === 'string'
              ? status.failure_reason
              : typeof status.message === 'string'
                ? status.message
                : 'Analysis failed'
          )
          return
        }

        if (st === 'completed') {
          stopped = true
          stopPolling()
          const finalResponse = await apiClient(`/api/analysis/analyze/${analysisId}`)
          if (!finalResponse.ok) {
            failRun('Failed to get analysis results')
            return
          }
          const finalAnalysis: Analysis = await finalResponse.json()
          setAnalysis(finalAnalysis)
          setAnalyzing(false)
          setError(null)
          onAnalysisCompletedRef.current(finalAnalysis)
        }
      } catch (err) {
        console.error('Analysis poll error:', err)
        transientFailures += 1
        if (transientFailures >= MAX_TRANSIENT_POLL_FAILURES) {
          failRun(err instanceof Error ? err.message : 'Analysis failed')
        }
      } finally {
        inFlight = false
      }
    }

    void pollOnce()
    const pollInterval = setInterval(() => {
      void pollOnce()
    }, 2000)

    const timeoutId = setTimeout(() => {
      if (isAnalyzingRef.current && !stopped) {
        failRun('Analysis timed out. The run may still finish in the background — check Reviews.')
      }
    }, CLIENT_POLL_TIMEOUT_MS)

    const cleanup = () => {
      stopped = true
      clearInterval(pollInterval)
      clearTimeout(timeoutId)
    }
    pollCleanupRef.current = cleanup
    return cleanup
  }

  const startAnalysis = async () => {
    stopPolling()
    setAnalyzing(true)
    setAnalysis(null)
    setError(null)
    setProgress(0)
    setLiveStatus(null)

    const docId = document.id?.trim()
    try {
      const response = await apiClient('/api/analysis/analyze', {
        method: 'POST',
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
      const analysisId = initialAnalysis.analysis_id
      if (!analysisId) {
        throw new Error('Analysis failed to start: missing analysis id')
      }
      if (docId) autoStartedRuns.set(docId, { analysisId })
      // Keep placeholder out of the "complete" UI — only poll until terminal status.
      scheduleStatusPolling(analysisId)
    } catch (err) {
      console.error('Analysis start error:', err)
      setError(err instanceof Error ? err.message : 'Analysis failed')
      setAnalyzing(false)
      if (docId) autoStartedRuns.delete(docId)
    }
  }

  useEffect(() => {
    const aid = existingAnalysisId?.trim()
    if (aid) {
      setAnalyzing(true)
      setAnalysis(null)
      setError(null)
      setProgress(0)
      const cleanup = scheduleStatusPolling(aid)
      return () => {
        cleanup()
        pollCleanupRef.current = null
      }
    }

    const docId = document.id?.trim()
    if (!docId) return

    const existingRun = autoStartedRuns.get(docId)
    if (existingRun && existingRun !== 'pending') {
      setAnalyzing(true)
      setError(null)
      const cleanup = scheduleStatusPolling(existingRun.analysisId)
      return () => {
        cleanup()
        pollCleanupRef.current = null
      }
    }

    if (existingRun === 'pending') {
      setAnalyzing(true)
      const wait = setInterval(() => {
        const run = autoStartedRuns.get(docId)
        if (run && run !== 'pending') {
          clearInterval(wait)
          scheduleStatusPolling(run.analysisId)
        }
        if (!autoStartedRuns.has(docId)) {
          clearInterval(wait)
        }
      }, 250)
      return () => clearInterval(wait)
    }

    autoStartedRuns.set(docId, 'pending')
    void startAnalysis()
    return () => {
      stopPolling()
      pollCleanupRef.current = null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- bootstrap once per document / existing analysis id
  }, [existingAnalysisId, document.id])

  // Only set once status is completed — never treat start placeholders as done.
  const analysisComplete = !!analysis && !analyzing

  // ---------- Detailed (ReportView) ----------
  if (analysisComplete && showDetailedView) {
    return (
      <div className="space-y-3">
        <button onClick={() => setShowDetailedView(false)} className="btn btn-secondary">
          <ArrowLeftIcon className="w-3.5 h-3.5" />
          Back to summary
        </button>
        <ReportView analysis={analysis} darkMode={darkMode} />
      </div>
    )
  }

  // ---------- Summary ----------
  if (analysisComplete) {
    return (
      <div className="space-y-3">
        <div className="panel relative">
          {analysis.duration_seconds && (
            <div className="absolute top-2 right-3 text-2xs text-fg-subtle flex items-center gap-1">
              <ClockIcon className="w-3 h-3" />
              {analysis.duration_seconds.toFixed(1)}s
            </div>
          )}

          <div className="panel-body">
            <div className="flex items-center gap-3 mb-4">
              <div
                className="w-9 h-9 rounded-md flex items-center justify-center flex-shrink-0"
                style={{ background: 'rgb(var(--ok) / 0.15)', color: 'rgb(var(--ok))' }}
              >
                <CheckCircleIcon className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-fg">Security analysis complete</h3>
                <p className="text-xs text-fg-muted">
                  Results are ready for review.
                </p>
              </div>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5 mb-4">
              <SummaryStat label="Components" value={analysis.components.length} tone="accent" />
              <SummaryStat label="Threats"    value={analysis.threats.length}    tone="warn" />
              <SummaryStat label="Findings"   value={analysis.findings.length}   tone="bad" />
              <SummaryStat
                label="Confidence"
                value={`${(analysis.confidence_score * 100).toFixed(0)}%`}
                tone="ok"
              />
            </div>

            {analysis.summary?.executive_summary && (
              <p className="text-sm text-fg-muted leading-relaxed mb-4">
                {analysis.summary.executive_summary}
              </p>
            )}

            <div className="flex flex-wrap gap-2">
              <button onClick={() => setShowExportOptions((v) => !v)} className="btn btn-secondary">
                Export report
              </button>
              <button
                onClick={() => setShowConfluenceOptions((v) => !v)}
                className="btn btn-secondary"
              >
                Save to Confluence
              </button>
              <button
                onClick={() => setShowNotionOptions((v) => !v)}
                className="btn btn-secondary"
              >
                Save to Notion
              </button>
              <button onClick={() => setShowJiraOptions((v) => !v)} className="btn btn-secondary">
                Create Jira tickets
              </button>
              <button onClick={() => setShowDetailedView(true)} className="btn btn-secondary">
                Detailed analysis
              </button>
              <button onClick={() => setShowRawOutput((v) => !v)} className="btn btn-secondary">
                {showRawOutput ? 'Hide raw output' : 'Raw output'}
              </button>
              <button onClick={() => onAnalysisCompleted(analysis)} className="btn btn-primary">
                Continue to chat
              </button>
            </div>
          </div>

          {showExportOptions && (
            <div className="panel-footer !block p-4">
              <ExportOptions
                analysis={analysis}
                onExportComplete={() => setShowExportOptions(false)}
              />
            </div>
          )}
          {showConfluenceOptions && (
            <div className="panel-footer !block p-4">
              <ConfluenceSaveOptions
                analysis={analysis}
                onSaveComplete={() => setShowConfluenceOptions(false)}
              />
            </div>
          )}
          {showNotionOptions && (
            <div className="panel-footer !block p-4">
              <NotionSaveOptions
                analysis={analysis}
                onSaveComplete={() => setShowNotionOptions(false)}
              />
            </div>
          )}
          {showJiraOptions && (
            <div className="panel-footer !block p-4">
              <JiraTicketOptions
                analysis={analysis}
                onTicketsCreated={() => setShowJiraOptions(false)}
              />
            </div>
          )}
          {showRawOutput && (
            <div className="panel-footer !block p-4">
              <EnhancedRawOutputViewer analysis={analysis} darkMode={darkMode} />
            </div>
          )}
        </div>
      </div>
    )
  }

  // ---------- Pre-run / Running ----------
  return (
    <div className="space-y-3">
      <div className="panel">
        <div className="panel-header">
          <span>Document</span>
        </div>
        <div className="panel-body flex items-center justify-between gap-3">
          <div className="min-w-0">
            <div className="text-sm font-medium text-fg truncate">
              {document.filename || document.title || 'Document'}
            </div>
            <div className="text-2xs text-fg-subtle">
              {document.size_bytes
                ? `${(document.size_bytes / 1024 / 1024).toFixed(2)} MB`
                : 'Size unknown'}
            </div>
          </div>
        </div>
      </div>

      {analyzing || !error ? (
        <div className="space-y-3">
          {liveStatus ? (
            <AnalysisStatusPanel live={liveStatus} />
          ) : (
            <div className="panel p-5">
              <div className="flex items-center gap-3 mb-3">
                <div className="w-3 h-3 rounded-full border-2 border-border border-t-accent animate-spin" />
                <div>
                  <div className="text-sm font-medium text-fg">
                    {analyzing ? 'Security review in progress…' : 'Starting security review…'}
                  </div>
                  <div className="text-2xs text-fg-muted">
                    Analysis starts automatically — waiting for the first status update…
                  </div>
                </div>
              </div>
              <div className="h-1.5 rounded-full bg-panel-2 border border-border overflow-hidden">
                <div
                  className="h-full transition-all duration-500"
                  style={{
                    width: `${Math.max(progress, analyzing ? 8 : 4)}%`,
                    background: 'rgb(var(--accent))',
                  }}
                />
              </div>
            </div>
          )}
          {existingAnalysisId?.trim() ? (
            <p className="text-2xs text-fg-subtle px-1">
              Tracking the review that was started automatically for this document.
            </p>
          ) : null}
        </div>
      ) : null}

      {error && (
        <div
          className="panel flex items-start gap-3 px-3 py-3 text-sm"
          style={{ borderColor: 'rgb(var(--bad) / 0.35)' }}
        >
          <ExclamationTriangleIcon className="w-4 h-4 text-[rgb(var(--bad))] flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <div className="font-medium text-fg">Analysis failed</div>
            <div className="text-xs text-fg-muted mt-0.5">{error}</div>
            <button
              onClick={() => {
                const docId = document.id?.trim()
                if (docId) autoStartedRuns.delete(docId)
                void startAnalysis()
              }}
              className="btn btn-secondary mt-2"
            >
              Try again
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

function SummaryStat({
  label,
  value,
  tone,
}: {
  label: string
  value: number | string
  tone: 'accent' | 'ok' | 'warn' | 'bad'
}) {
  const toneFg: Record<string, string> = {
    accent: 'rgb(var(--accent))',
    ok:     'rgb(var(--ok))',
    warn:   'rgb(var(--warn))',
    bad:    'rgb(var(--bad))',
  }
  return (
    <div className="rounded-md border border-border bg-panel-2 px-3 py-2">
      <div className="text-lg font-semibold tabular" style={{ color: toneFg[tone] }}>
        {value}
      </div>
      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-muted">{label}</div>
    </div>
  )
}
