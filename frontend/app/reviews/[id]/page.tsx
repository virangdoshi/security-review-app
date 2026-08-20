'use client'

import { useState, useEffect } from 'react'
import { useParams } from 'next/navigation'
import { Analysis } from '@/types'
import {
  ShieldCheckIcon,
  ExclamationTriangleIcon,
  ClockIcon,
  MagnifyingGlassIcon,
  FunnelIcon,
  DocumentTextIcon,
  ChartBarIcon,
  CogIcon,
} from '@heroicons/react/24/outline'
import { formatToLocalDate } from '@/lib/dateUtils'
import { apiClient } from '@/lib/apiClient'
import ReportView from '@/components/ReportView'
import EnhancedRawOutputViewer from '@/components/EnhancedRawOutputViewer'
import FindingCardAccordion from '@/components/FindingCardAccordion'
import PageShell from '@/components/PageShell'
import AnalysisStatusPanel, {
  AnalysisLiveStatus,
  isAnalysisRunning,
} from '@/components/AnalysisStatusPanel'
function severityTone(severity?: string) {
  switch ((severity || '').toLowerCase()) {
    case 'critical':
      return 'bad'
    case 'high':
      return 'bad'
    case 'medium':
      return 'warn'
    case 'low':
      return 'ok'
    default:
      return 'accent'
  }
}

function threatBadge(category?: string) {
  return 'badge-bad'
}

function levelBadge(level?: string) {
  switch ((level || '').toLowerCase()) {
    case 'high':
      return 'badge-bad'
    case 'medium':
      return 'badge-warn'
    case 'low':
      return 'badge-ok'
    default:
      return 'badge-neutral'
  }
}

function classificationBadge(value?: string) {
  switch (value) {
    case 'public':
      return 'badge-ok'
    case 'internal':
      return 'badge-accent'
    case 'confidential':
      return 'badge-warn'
    case 'restricted':
      return 'badge-bad'
    default:
      return 'badge-neutral'
  }
}

export default function SimplifiedReviewPage() {
  const params = useParams()
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedSeverity, setSelectedSeverity] = useState<string>('all')
  const [selectedPriority, setSelectedPriority] = useState<string>('all')
  const [showFilters, setShowFilters] = useState(false)
  const [viewMode, setViewMode] = useState<'summary' | 'detailed' | 'raw'>('summary')
  const [liveStatus, setLiveStatus] = useState<AnalysisLiveStatus | null>(null)

  useEffect(() => {
    if (!params.id) return
    const analysisId = params.id as string
    let active = true
    let intervalId: ReturnType<typeof setInterval> | null = null

    const applyStatus = (payload: Record<string, unknown>) => {
      const status = String(payload.status ?? '').toLowerCase()
      const timing =
        payload.timing && typeof payload.timing === 'object'
          ? (payload.timing as Record<string, unknown>)
          : {}
      const next: AnalysisLiveStatus = {
        status,
        message: typeof payload.message === 'string' ? payload.message : null,
        progress:
          typeof payload.progress === 'number' ? payload.progress : null,
        started_at:
          typeof payload.started_at === 'string' ? payload.started_at : null,
        completed_at:
          typeof payload.completed_at === 'string' ? payload.completed_at : null,
        elapsed_seconds:
          typeof timing.elapsed_seconds === 'number'
            ? timing.elapsed_seconds
            : null,
        findings_count:
          typeof payload.findings_count === 'number'
            ? payload.findings_count
            : null,
        components_count:
          typeof payload.components_count === 'number'
            ? payload.components_count
            : null,
        failure_reason:
          typeof payload.failure_reason === 'string'
            ? payload.failure_reason
            : null,
      }
      setLiveStatus(next)
      return next
    }

    let inFlight = false
    const pollStatus = async () => {
      if (!active || inFlight) return
      inFlight = true
      try {
        const response = await apiClient(
          `/api/analysis/analyze/${analysisId}/status`,
          { cache: 'no-store' }
        )
        if (!response.ok) {
          if (response.status === 404) {
            setLoading(false)
            setError('The security review could not be found or may have been deleted.')
            if (intervalId) {
              clearInterval(intervalId)
              intervalId = null
            }
          }
          return
        }

        const payload = await response.json()
        if (!active) return
        const next = applyStatus(payload)
        const status = next.status

        if (status === 'completed') {
          if (intervalId) {
            clearInterval(intervalId)
            intervalId = null
          }
          await fetchAnalysis(analysisId, { active: () => active })
        } else if (status === 'failed') {
          if (intervalId) {
            clearInterval(intervalId)
            intervalId = null
          }
          setAnalysis(null)
          setLoading(false)
          setError(
            next.failure_reason ||
              next.message ||
              'Analysis failed'
          )
        } else if (isAnalysisRunning(status)) {
          // Keep placeholder results out of the completed dashboard.
          setAnalysis(null)
          setLoading(false)
        }
      } catch (err) {
        console.error('Error polling analysis status:', err)
      } finally {
        inFlight = false
      }
    }

    // Status first — avoids briefly rendering empty "complete" placeholder results.
    void pollStatus()
    intervalId = setInterval(() => {
      void pollStatus()
    }, 4000)
    return () => {
      active = false
      if (intervalId) clearInterval(intervalId)
    }
  }, [params.id])

  const fetchAnalysis = async (
    analysisId: string,
    opts?: { active?: () => boolean }
  ) => {
    const stillActive = opts?.active ?? (() => true)
    try {
      setLoading(true)

      const response = await apiClient(`/api/analysis/analyze/${analysisId}`)
      if (!response.ok) {
        throw new Error(`Failed to fetch analysis: ${response.statusText}`)
      }

      const data = await response.json()
      if (!stillActive()) return

      const statusLower =
        typeof data.status === 'string' ? data.status.toLowerCase() : ''
      if (typeof data.status === 'string') {
        setLiveStatus((prev) => ({
          status: statusLower,
          message: prev?.message ?? null,
          progress: prev?.progress ?? null,
          started_at: prev?.started_at ?? null,
          completed_at: prev?.completed_at ?? null,
          elapsed_seconds: prev?.elapsed_seconds ?? null,
          findings_count: prev?.findings_count ?? null,
          components_count: prev?.components_count ?? null,
          failure_reason: prev?.failure_reason ?? null,
        }))
      }

      if (isAnalysisRunning(statusLower)) {
        setAnalysis(null)
        setError(null)
        return
      }
      if (statusLower === 'failed') {
        setAnalysis(null)
        setError(
          (typeof data.failure_reason === 'string' && data.failure_reason) ||
            (typeof data.error === 'string' && data.error) ||
            'Analysis failed'
        )
        return
      }

      setError(null)

      const sanitizedData = {
        analysis_id: data.analysis_id || '',
        document_id: data.document_id || '',
        document_title: data.document_title || 'Unknown document',
        timestamp: data.timestamp || new Date().toISOString(),
        components: Array.isArray(data.components) ? data.components : [],
        threats: Array.isArray(data.threats) ? data.threats : [],
        findings: Array.isArray(data.findings) ? data.findings : [],
        detailed_risks: Array.isArray(data.detailed_risks) ? data.detailed_risks : [],
        gap_analysis: data.gap_analysis || {
          missing_information: [],
          unclear_requirements: [],
          security_gaps: [],
        },
        summary:
          data.summary || {
            executive_summary: 'No summary available',
            key_findings: [],
            risk_overview: {
              critical_count: 0,
              high_count: 0,
              medium_count: 0,
              low_count: 0,
              overall_risk_level: 'low' as const,
            },
            compliance_status: {
              compliant_areas: [],
              non_compliant_areas: [],
              overall_status: 'non_compliant' as const,
            },
          },
        confidence_score:
          typeof data.confidence_score === 'number' ? data.confidence_score : 0,
        analysis_metadata: data.analysis_metadata || {},
        raw_llm_output: data.raw_llm_output || '',
      }

      if (!stillActive()) return
      setAnalysis(sanitizedData)
    } catch (err) {
      if (!stillActive()) return
      setError(err instanceof Error ? err.message : 'Failed to fetch analysis')
      console.error('Error fetching analysis:', err)
    } finally {
      if (stillActive()) setLoading(false)
    }
  }

  const getFilteredFindings = () => {
    if (!analysis) return []
    let filtered = [...analysis.findings]
    if (searchQuery) {
      const q = searchQuery.toLowerCase()
      filtered = filtered.filter(
        (finding) =>
          finding.title.toLowerCase().includes(q) ||
          finding.description.toLowerCase().includes(q)
      )
    }
    if (selectedSeverity !== 'all') {
      filtered = filtered.filter((finding) => finding.severity === selectedSeverity)
    }
    if (selectedPriority !== 'all') {
      filtered = filtered.filter((finding) => finding.priority === selectedPriority)
    }
    return filtered
  }

  const getRiskLevel = () => {
    if (!analysis || !analysis.findings) return { level: 'LOW', tone: 'ok', score: 0 }
    const criticalCount = analysis.findings.filter((f) => f.priority === 'P0').length
    const highCount = analysis.findings.filter((f) => f.priority === 'P1').length
    const mediumCount = analysis.findings.filter((f) => f.priority === 'P2').length
    const lowCount = analysis.findings.filter((f) => f.priority === 'P3').length
    const riskScore = Math.min(
      100,
      criticalCount * 25 + highCount * 15 + mediumCount * 10 + lowCount * 5
    )
    if (riskScore > 75) return { level: 'CRITICAL', tone: 'crit', score: riskScore }
    if (riskScore > 50) return { level: 'HIGH', tone: 'bad', score: riskScore }
    if (riskScore > 25) return { level: 'MEDIUM', tone: 'warn', score: riskScore }
    return { level: 'LOW', tone: 'ok', score: riskScore }
  }

  const filteredFindings = getFilteredFindings()
  const riskLevel = getRiskLevel()
  const running = liveStatus ? isAnalysisRunning(liveStatus.status) : false

  if (loading && !analysis) {
    return (
      <PageShell
        crumbs={[{ label: 'Reviews', href: '/reviews' }, { label: 'Loading…' }]}
        title="Loading security review"
      >
        <div className="space-y-4">
          {liveStatus ? <AnalysisStatusPanel live={liveStatus} /> : null}
          <div className="panel p-12 flex items-center justify-center">
            <div className="flex items-center gap-3 text-fg-muted text-sm">
              <div className="w-3 h-3 rounded-full border-2 border-border border-t-accent animate-spin" />
              {running
                ? 'Waiting for analysis results…'
                : 'Preparing analysis details…'}
            </div>
          </div>
        </div>
      </PageShell>
    )
  }

  if ((error || !analysis) && !running) {
    return (
      <PageShell
        crumbs={[{ label: 'Reviews', href: '/reviews' }, { label: 'Error' }]}
        title="Unable to load review"
        showBack
        backHref="/reviews"
      >
        <div className="space-y-4">
          {liveStatus ? <AnalysisStatusPanel live={liveStatus} /> : null}
          <div className="panel p-5" style={{ borderColor: 'rgb(var(--bad) / 0.35)' }}>
            <div className="flex items-start gap-3">
              <ExclamationTriangleIcon
                className="w-5 h-5 flex-shrink-0 mt-0.5"
                style={{ color: 'rgb(var(--bad))' }}
              />
              <div>
                <h3 className="text-sm font-semibold text-fg">Unable to load review</h3>
                <p className="text-xs text-fg-muted mt-1">
                  {error ||
                    'The security review could not be found or may have been deleted.'}
                </p>
              </div>
            </div>
          </div>
        </div>
      </PageShell>
    )
  }

  if (!analysis) {
    return (
      <PageShell
        crumbs={[{ label: 'Reviews', href: '/reviews' }, { label: 'In progress' }]}
        title="Security review in progress"
        showBack
        backHref="/reviews"
      >
        <div className="space-y-4">
          {liveStatus ? (
            <AnalysisStatusPanel live={liveStatus} />
          ) : (
            <div className="panel p-12 flex items-center justify-center">
              <div className="flex items-center gap-3 text-fg-muted text-sm">
                <div className="w-3 h-3 rounded-full border-2 border-border border-t-accent animate-spin" />
                Checking analysis status…
              </div>
            </div>
          )}
        </div>
      </PageShell>
    )
  }

  const criticalCount = analysis.findings.filter((f) => f.priority === 'P0').length
  const highCount = analysis.findings.filter((f) => f.priority === 'P1').length
  const mediumCount = analysis.findings.filter((f) => f.priority === 'P2').length

  const viewTabs: Array<{ id: typeof viewMode; label: string }> = [
    { id: 'summary', label: 'Summary' },
    { id: 'detailed', label: 'Detailed' },
    { id: 'raw', label: 'Raw output' },
  ]

  return (
    <PageShell
      crumbs={[{ label: 'Reviews', href: '/reviews' }, { label: analysis.document_title }]}
      title={analysis.document_title}
      description={
        <span className="inline-flex items-center gap-1.5">
          <ClockIcon className="w-3 h-3" />
          {formatToLocalDate(analysis.timestamp, {
            year: 'numeric',
            month: 'long',
            day: 'numeric',
          })}
        </span>
      }
      showBack
      backHref="/reviews"
      actions={
        <span className={`badge badge-${riskLevel.tone}`}>
          {riskLevel.level} RISK · <span className="font-mono tabular-nums">{riskLevel.score}</span>
        </span>
      }
    >
      <div className="space-y-4">
        {liveStatus && (running || liveStatus.status === 'failed') ? (
          <AnalysisStatusPanel live={liveStatus} />
        ) : null}

        <div className="panel">
          <div className="panel-header">
            <span className="flex items-center gap-2">
              <ChartBarIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
              Risk dashboard
            </span>
          </div>
          <div className="p-4 grid grid-cols-2 md:grid-cols-4 gap-3">
            <div className="kpi">
              <div className="kpi-label">Risk score</div>
              <div className="kpi-value" style={{ color: `rgb(var(--${riskLevel.tone}))` }}>
                {riskLevel.score}
              </div>
            </div>
            <div className="kpi">
              <div className="kpi-label">Critical (P0)</div>
              <div className="kpi-value" style={{ color: 'rgb(var(--crit))' }}>
                {criticalCount}
              </div>
            </div>
            <div className="kpi">
              <div className="kpi-label">High (P1)</div>
              <div className="kpi-value" style={{ color: 'rgb(var(--bad))' }}>
                {highCount}
              </div>
            </div>
            <div className="kpi">
              <div className="kpi-label">Medium (P2)</div>
              <div className="kpi-value" style={{ color: 'rgb(var(--warn))' }}>
                {mediumCount}
              </div>
            </div>
          </div>

          {analysis.duration_seconds && (
            <div className="border-t border-border p-4 grid grid-cols-2 md:grid-cols-4 gap-3">
              <div className="kpi">
                <div className="kpi-label">Total duration</div>
                <div className="kpi-value">{analysis.duration_seconds.toFixed(1)}s</div>
              </div>
              {analysis.processing_duration_seconds && (
                <div className="kpi">
                  <div className="kpi-label">Processing time</div>
                  <div className="kpi-value">
                    {analysis.processing_duration_seconds.toFixed(1)}s
                  </div>
                </div>
              )}
              <div className="kpi">
                <div className="kpi-label">Components</div>
                <div className="kpi-value">{analysis.components?.length || 0}</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Confidence</div>
                <div className="kpi-value" style={{ color: 'rgb(var(--ok))' }}>
                  {(analysis.confidence_score * 100).toFixed(0)}%
                </div>
              </div>
            </div>
          )}
        </div>

        {analysis.summary?.document_summary && (
          <div className="panel">
            <div className="panel-header">
              <span className="flex items-center gap-2">
                <DocumentTextIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
                Document summary
              </span>
            </div>
            <div className="p-4 space-y-4">
              {analysis.summary.document_summary.purpose && (
                <div>
                  <h3 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
                    Purpose
                  </h3>
                  <p className="text-xs text-fg-muted leading-relaxed">
                    {analysis.summary.document_summary.purpose}
                  </p>
                </div>
              )}

              {analysis.summary.document_summary.scope && (
                <div>
                  <h3 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
                    Scope
                  </h3>
                  <div className="space-y-2">
                    {analysis.summary.document_summary.scope.in_scope && (
                      <div>
                        <span className="text-2xs text-fg-subtle">In scope:</span>
                        <div className="flex flex-wrap gap-1 mt-1">
                          {analysis.summary.document_summary.scope.in_scope.map(
                            (item: string, idx: number) => (
                              <span key={idx} className="badge badge-ok">
                                {item}
                              </span>
                            )
                          )}
                        </div>
                      </div>
                    )}
                    {analysis.summary.document_summary.scope.out_of_scope && (
                      <div>
                        <span className="text-2xs text-fg-subtle">Out of scope:</span>
                        <div className="flex flex-wrap gap-1 mt-1">
                          {analysis.summary.document_summary.scope.out_of_scope.map(
                            (item: string, idx: number) => (
                              <span key={idx} className="badge badge-neutral">
                                {item}
                              </span>
                            )
                          )}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {analysis.summary.document_summary.key_components &&
                analysis.summary.document_summary.key_components.length > 0 && (
                  <div>
                    <h3 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
                      Key components
                    </h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2">
                      {analysis.summary.document_summary.key_components.map(
                        (component: string, idx: number) => (
                          <div key={idx} className="panel p-2.5">
                            <div className="text-xs font-medium text-fg">{component}</div>
                          </div>
                        )
                      )}
                    </div>
                  </div>
                )}

              {analysis.summary.document_summary.existing_controls &&
                analysis.summary.document_summary.existing_controls.length > 0 && (
                  <div>
                    <h3 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
                      Existing controls
                    </h3>
                    <ul className="space-y-0.5">
                      {analysis.summary.document_summary.existing_controls.map(
                        (control: string, idx: number) => (
                          <li
                            key={idx}
                            className="text-xs text-fg-muted flex items-start gap-1.5"
                          >
                            <span style={{ color: 'rgb(var(--ok))' }}>•</span>
                            {control}
                          </li>
                        )
                      )}
                    </ul>
                  </div>
                )}

              {analysis.summary.document_summary.stakeholders &&
                analysis.summary.document_summary.stakeholders.length > 0 && (
                  <div>
                    <h3 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
                      Stakeholders
                    </h3>
                    <div className="flex flex-wrap gap-1">
                      {analysis.summary.document_summary.stakeholders.map(
                        (stakeholder: string, idx: number) => (
                          <span key={idx} className="badge badge-accent">
                            {stakeholder}
                          </span>
                        )
                      )}
                    </div>
                  </div>
                )}

              {analysis.summary.document_summary.key_findings &&
                analysis.summary.document_summary.key_findings.length > 0 && (
                  <div>
                    <h3 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
                      Key findings
                    </h3>
                    <div className="space-y-1.5">
                      {analysis.summary.document_summary.key_findings.map(
                        (finding: string, idx: number) => (
                          <div
                            key={idx}
                            className="panel p-2.5"
                            style={{
                              borderColor: 'rgb(var(--warn) / 0.35)',
                              background: 'rgb(var(--warn) / 0.05)',
                            }}
                          >
                            <p className="text-xs text-fg">{finding}</p>
                          </div>
                        )
                      )}
                    </div>
                  </div>
                )}
            </div>
          </div>
        )}

        {analysis.summary?.executive_summary && (
          <div className="panel">
            <div className="panel-header">
              <span className="flex items-center gap-2">
                <ChartBarIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
                Executive summary
              </span>
            </div>
            <div className="p-4 space-y-3">
              <p className="text-xs text-fg-muted leading-relaxed">
                {analysis.summary.executive_summary}
              </p>
              {analysis.summary.key_findings && analysis.summary.key_findings.length > 0 && (
                <div className="pt-3 border-t border-border">
                  <h3 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
                    Key findings
                  </h3>
                  <ul className="space-y-0.5">
                    {analysis.summary.key_findings.map((finding, idx) => (
                      <li
                        key={idx}
                        className="text-xs text-fg-muted flex items-start gap-1.5"
                      >
                        <span style={{ color: 'rgb(var(--accent))' }}>•</span>
                        {finding}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>
        )}

        {analysis.components && analysis.components.length > 0 && (
          <div className="panel">
            <div className="panel-header">
              <span className="flex items-center gap-2">
                <CogIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
                System components
              </span>
              <span className="text-2xs text-fg-subtle tabular-nums normal-case tracking-normal">
                {analysis.components.length} total
              </span>
            </div>
            <div className="p-4 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {analysis.components.map((component, index) => (
                <div key={index} className="panel p-3">
                  <div className="text-sm font-semibold text-fg">{component.name}</div>
                  <span className="badge badge-neutral mt-1">{component.type}</span>
                  {component.description && (
                    <p className="text-xs text-fg-muted mt-2">{component.description}</p>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {analysis.threats && analysis.threats.length > 0 && (
          <div className="panel">
            <div className="panel-header">
              <span className="flex items-center gap-2">
                <ShieldCheckIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
                STRIDE threat model
              </span>
              <span className="text-2xs text-fg-subtle tabular-nums normal-case tracking-normal">
                {analysis.threats.length} threats
              </span>
            </div>
            <div className="p-4 space-y-2">
              {analysis.threats.slice(0, 5).map((threat, index) => (
                <div key={index} className="panel p-3">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-1.5 mb-1.5 flex-wrap">
                        <span className={`badge ${threatBadge(threat.category)}`}>
                          {threat.category}
                        </span>
                        {threat.component && (
                          <span className="badge badge-neutral">{threat.component}</span>
                        )}
                      </div>
                      <h3 className="text-sm font-medium text-fg mb-1">
                        {threat.category} threat
                      </h3>
                      <p className="text-xs text-fg-muted">{threat.description}</p>
                    </div>
                    <div className="flex flex-col gap-1 flex-shrink-0">
                      <span className={`badge ${levelBadge(threat.likelihood)}`}>
                        {threat.likelihood}
                      </span>
                      <span className={`badge ${levelBadge(threat.impact)}`}>
                        {threat.impact}
                      </span>
                    </div>
                  </div>
                </div>
              ))}
              {analysis.threats.length > 5 && (
                <div className="text-center text-2xs text-fg-subtle p-2 rounded bg-panel-2 border border-border">
                  … and {analysis.threats.length - 5} more threats
                </div>
              )}
            </div>
          </div>
        )}

        <div className="panel">
          <div className="panel-header">
            <span className="flex items-center gap-2">
              <DocumentTextIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
              Analysis view
            </span>
            <div className="inline-flex items-center gap-0.5 p-0.5 rounded border border-border bg-panel-2 normal-case tracking-normal">
              {viewTabs.map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setViewMode(tab.id)}
                  className={`px-2.5 py-1 text-2xs font-medium rounded transition-colors ${
                    viewMode === tab.id
                      ? 'bg-accent text-white'
                      : 'text-fg-muted hover:text-fg'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {viewMode === 'detailed' && <ReportView analysis={analysis} />}
        {viewMode === 'raw' && <EnhancedRawOutputViewer analysis={analysis} />}

        {viewMode === 'summary' && (
          <>
            <div className="panel">
              <div className="panel-header">
                <span className="flex items-center gap-2">
                  <DocumentTextIcon
                    className="w-4 h-4"
                    style={{ color: 'rgb(var(--accent))' }}
                  />
                  Security findings
                </span>
                <div className="flex items-center gap-2 normal-case tracking-normal">
                  <span className="text-2xs text-fg-subtle tabular-nums">
                    {filteredFindings.length} of {analysis.findings.length}
                  </span>
                  <button
                    onClick={() => setShowFilters(!showFilters)}
                    className="btn btn-outline h-7 px-2 text-2xs"
                  >
                    <FunnelIcon className="w-3.5 h-3.5" />
                    Filters
                  </button>
                </div>
              </div>

              {showFilters && (
                <div className="p-4 grid grid-cols-1 md:grid-cols-3 gap-2 border-t border-border">
                  <div className="relative">
                    <MagnifyingGlassIcon className="absolute left-2.5 top-1/2 -translate-y-1/2 h-4 w-4 text-fg-subtle" />
                    <input
                      type="text"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Search findings…"
                      className="input pl-8"
                    />
                  </div>
                  <select
                    value={selectedSeverity}
                    onChange={(e) => setSelectedSeverity(e.target.value)}
                    className="input"
                  >
                    <option value="all">All severities</option>
                    <option value="critical">Critical</option>
                    <option value="high">High</option>
                    <option value="medium">Medium</option>
                    <option value="low">Low</option>
                  </select>
                  <select
                    value={selectedPriority}
                    onChange={(e) => setSelectedPriority(e.target.value)}
                    className="input"
                  >
                    <option value="all">All priorities</option>
                    <option value="P0">P0 — Critical</option>
                    <option value="P1">P1 — High</option>
                    <option value="P2">P2 — Medium</option>
                    <option value="P3">P3 — Low</option>
                  </select>
                </div>
              )}
            </div>

            <div className="space-y-2">
              {filteredFindings.map((finding, index) => (
                <FindingCardAccordion
                  key={finding.id || index}
                  finding={finding as any}
                />
              ))}
            </div>

            {filteredFindings.length === 0 && (
              <div className="panel p-10 text-center">
                <ShieldCheckIcon className="h-10 w-10 mx-auto mb-3 text-fg-subtle" />
                <p className="text-sm text-fg-muted">
                  No findings match your current filters.
                </p>
              </div>
            )}
          </>
        )}
      </div>
    </PageShell>
  )
}
