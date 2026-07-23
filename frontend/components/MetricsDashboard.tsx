'use client'

import { useState, useEffect } from 'react'
import {
  ChartBarIcon,
  ArrowTrendingUpIcon,
  ShieldCheckIcon,
  ExclamationTriangleIcon,
  CalendarIcon,
} from '@heroicons/react/24/outline'

interface MetricData {
  total_analyses: number
  analyses_this_month: number
  avg_confidence_score: number
  critical_findings: number
  high_findings: number
  medium_findings: number
  low_findings: number
  trends: {
    monthly_analyses: Array<{ month: string; count: number }>
    finding_severity_trend: Array<{
      month: string
      critical: number
      high: number
      medium: number
      low: number
    }>
    confidence_trend: Array<{ month: string; avg_confidence: number }>
  }
  top_threats: Array<{ category: string; count: number; percentage: number }>
  component_risk: Array<{
    component: string
    risk_score: number
    findings_count: number
  }>
}

const SEVERITY_TONES: Record<string, string> = {
  critical: 'crit',
  high: 'bad',
  medium: 'warn',
  low: 'ok',
}

function riskTone(score: number) {
  if (score >= 8) return 'crit'
  if (score >= 6) return 'bad'
  if (score >= 4) return 'warn'
  return 'ok'
}

export default function MetricsDashboard() {
  const [metrics, setMetrics] = useState<MetricData | null>(null)
  const [loading, setLoading] = useState(true)
  const [timeRange, setTimeRange] = useState<'30d' | '90d' | '1y'>('90d')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    loadMetrics()
  }, [timeRange])

  const loadMetrics = async () => {
    setLoading(true)
    setError(null)
    try {
      if (!process.env.NEXT_PUBLIC_API_URL) {
        throw new Error('NEXT_PUBLIC_API_URL is not set')
      }

      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/metrics/metrics?time_range=${timeRange}`
      )

      if (response.ok) {
        const data = await response.json()
        setMetrics(data)
      } else {
        throw new Error(
          `Failed to load metrics: ${response.status} ${response.statusText}`
        )
      }
    } catch (error) {
      console.error('Failed to load metrics:', error)
      setMetrics(null)
      setError(error instanceof Error ? error.message : 'Failed to load metrics')
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="panel p-10 flex items-center justify-center">
        <div className="flex items-center gap-3 text-fg-muted text-sm">
          <div className="w-3 h-3 rounded-full border-2 border-border border-t-accent animate-spin" />
          Loading metrics…
        </div>
      </div>
    )
  }

  if (!metrics) {
    return (
      <div className="panel p-10 text-center">
        <ChartBarIcon className="h-10 w-10 mx-auto mb-3 text-fg-subtle" />
        <p className="text-sm text-fg-muted">
          {error || 'No metrics data available.'}
        </p>
      </div>
    )
  }

  const maxMonthly = Math.max(
    1,
    ...metrics.trends.monthly_analyses.map((m) => m.count)
  )
  const maxSeverity = Math.max(
    1,
    metrics.critical_findings,
    metrics.high_findings,
    metrics.medium_findings,
    metrics.low_findings
  )
  const totalFindings =
    metrics.critical_findings +
    metrics.high_findings +
    metrics.medium_findings +
    metrics.low_findings

  return (
    <div className="space-y-4">
      <div className="panel">
        <div className="panel-header">
          <span className="flex items-center gap-2">
            <ChartBarIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
            Security metrics
          </span>
          <div className="flex items-center gap-2 normal-case tracking-normal">
            <CalendarIcon className="w-3.5 h-3.5 text-fg-subtle" />
            <select
              value={timeRange}
              onChange={(e) =>
                setTimeRange(e.target.value as '30d' | '90d' | '1y')
              }
              className="input h-7 py-0 text-2xs"
            >
              <option value="30d">Last 30 days</option>
              <option value="90d">Last 90 days</option>
              <option value="1y">Last year</option>
            </select>
          </div>
        </div>
        <div className="p-4 grid grid-cols-2 md:grid-cols-4 gap-3">
          <div className="kpi">
            <div className="kpi-label">Total analyses</div>
            <div className="kpi-value">{metrics.total_analyses}</div>
            <div className="text-2xs mt-0.5" style={{ color: 'rgb(var(--ok))' }}>
              +{metrics.analyses_this_month} this month
            </div>
          </div>
          <div className="kpi">
            <div className="kpi-label">Avg confidence</div>
            <div className="kpi-value" style={{ color: 'rgb(var(--ok))' }}>
              {(metrics.avg_confidence_score * 100).toFixed(1)}%
            </div>
            <div className="text-2xs text-fg-subtle mt-0.5 inline-flex items-center gap-1">
              <ArrowTrendingUpIcon className="w-3 h-3" />
              Above target
            </div>
          </div>
          <div className="kpi">
            <div className="kpi-label">Critical findings</div>
            <div className="kpi-value" style={{ color: 'rgb(var(--crit))' }}>
              {metrics.critical_findings}
            </div>
            <div className="text-2xs mt-0.5 inline-flex items-center gap-1" style={{ color: 'rgb(var(--crit))' }}>
              <ExclamationTriangleIcon className="w-3 h-3" />
              Requires attention
            </div>
          </div>
          <div className="kpi">
            <div className="kpi-label">Total findings</div>
            <div className="kpi-value">{totalFindings}</div>
            <div className="text-2xs text-fg-subtle mt-0.5 inline-flex items-center gap-1">
              <ShieldCheckIcon className="w-3 h-3" />
              All severities
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <div className="panel">
          <div className="panel-header">
            <span>Analysis volume trend</span>
          </div>
          <div className="p-4">
            <div className="h-48 flex items-end gap-2">
              {metrics.trends.monthly_analyses.map((data) => (
                <div
                  key={data.month}
                  className="flex-1 flex flex-col items-center gap-1"
                >
                  <span className="text-2xs font-medium tabular-nums text-fg">
                    {data.count}
                  </span>
                  <div
                    className="w-full rounded-t transition-colors"
                    style={{
                      height: `${(data.count / maxMonthly) * 100}%`,
                      background: 'rgb(var(--accent))',
                      minHeight: '2px',
                    }}
                  />
                  <span className="text-2xs text-fg-subtle">{data.month}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <span>Finding severity distribution</span>
          </div>
          <div className="p-4 space-y-2.5">
            {(['critical', 'high', 'medium', 'low'] as const).map((severity) => {
              const count = metrics[
                `${severity}_findings` as keyof MetricData
              ] as number
              const tone = SEVERITY_TONES[severity]
              return (
                <div key={severity} className="flex items-center gap-3">
                  <div className="w-16 text-xs capitalize text-fg-muted">
                    {severity}
                  </div>
                  <div className="flex-1 h-5 rounded bg-panel-2 border border-border overflow-hidden">
                    <div
                      className="h-full transition-all"
                      style={{
                        width: `${(count / maxSeverity) * 100}%`,
                        background: `rgb(var(--${tone}))`,
                      }}
                    />
                  </div>
                  <div className="w-10 text-right text-xs font-mono tabular-nums text-fg">
                    {count}
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <div className="panel">
          <div className="panel-header">
            <span>Top threat categories</span>
          </div>
          <div className="p-4 space-y-2">
            {metrics.top_threats.map((threat, index) => (
              <div
                key={threat.category}
                className="flex items-center justify-between gap-3"
              >
                <div className="flex items-center gap-2 min-w-0">
                  <span
                    className="w-6 h-6 rounded-full flex items-center justify-center text-2xs font-mono tabular-nums"
                    style={{
                      background: 'rgb(var(--accent) / 0.15)',
                      color: 'rgb(var(--accent))',
                    }}
                  >
                    {index + 1}
                  </span>
                  <span className="text-xs font-medium text-fg truncate">
                    {threat.category}
                  </span>
                </div>
                <div className="flex items-center gap-2 flex-shrink-0">
                  <div className="w-24 h-1.5 rounded-full bg-panel-2 border border-border overflow-hidden">
                    <div
                      className="h-full"
                      style={{
                        width: `${threat.percentage}%`,
                        background: 'rgb(var(--accent))',
                      }}
                    />
                  </div>
                  <span className="text-xs font-mono tabular-nums text-fg-muted w-10 text-right">
                    {threat.count}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <span>High-risk components</span>
          </div>
          <div className="p-4 space-y-2">
            {metrics.component_risk.map((component) => {
              const tone = riskTone(component.risk_score)
              return (
                <div
                  key={component.component}
                  className="flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="text-xs font-medium text-fg truncate">
                      {component.component}
                    </div>
                    <div className="text-2xs text-fg-subtle">
                      {component.findings_count} findings
                    </div>
                  </div>
                  <div className="flex items-center gap-2 flex-shrink-0">
                    <div className="w-16 h-1.5 rounded-full bg-panel-2 border border-border overflow-hidden">
                      <div
                        className="h-full"
                        style={{
                          width: `${(component.risk_score / 10) * 100}%`,
                          background: `rgb(var(--${tone}))`,
                        }}
                      />
                    </div>
                    <span
                      className="text-xs font-mono tabular-nums w-10 text-right"
                      style={{ color: `rgb(var(--${tone}))` }}
                    >
                      {component.risk_score.toFixed(1)}
                    </span>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      </div>
    </div>
  )
}
