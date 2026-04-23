'use client'

import React, { useState } from 'react'
import {
  ClockIcon,
  CpuChipIcon,
  CurrencyDollarIcon,
  ChartBarIcon,
  BoltIcon,
  CheckCircleIcon,
  ExclamationTriangleIcon,
  InformationCircleIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  ServerIcon,
  SparklesIcon,
} from '@heroicons/react/24/outline'

interface PerformanceTransparencyPanelProps {
  analysis: any
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
}

function perfTone(value: number, thresholds: { good: number; warning: number }) {
  if (value <= thresholds.good) return 'rgb(var(--ok))'
  if (value <= thresholds.warning) return 'rgb(var(--warn))'
  return 'rgb(var(--bad))'
}

function optimizationBadge(level: string) {
  switch (level) {
    case 'maximum':
      return 'badge-ok'
    case 'high':
      return 'badge-accent'
    case 'medium':
      return 'badge-warn'
    case 'low':
      return 'badge-bad'
    default:
      return 'badge-neutral'
  }
}

export default function PerformanceTransparencyPanel({
  analysis,
}: PerformanceTransparencyPanelProps) {
  const [expandedMetrics, setExpandedMetrics] = useState<Set<string>>(new Set(['overview']))

  const toggleMetric = (metric: string) => {
    const next = new Set(expandedMetrics)
    if (next.has(metric)) next.delete(metric)
    else next.add(metric)
    setExpandedMetrics(next)
  }

  const analysisMetrics = analysis?.analysis_metrics || {}
  const durationSeconds = analysis?.duration_seconds || 0
  const processingDuration = analysis?.processing_duration_seconds || 0
  const setupDuration = analysis?.setup_duration_seconds || 0
  const components = analysis?.components || []

  const llmCallsUsed = analysisMetrics.llm_calls_used || 3
  const optimizationLevel = analysisMetrics.optimization_level || 'unknown'
  const stagesCompleted = analysisMetrics.stages_completed || 0
  const totalFindings = analysisMetrics.total_findings || 0
  const totalThreats = analysisMetrics.total_threats || 0
  const totalComplianceGaps = analysisMetrics.total_compliance_gaps || 0
  const criticalFindings = analysisMetrics.critical_findings || 0
  const highFindings = analysisMetrics.high_findings || 0

  const findingsPerSecond =
    durationSeconds > 0 ? parseFloat((totalFindings / durationSeconds).toFixed(2)) : 0
  const componentsPerSecond =
    durationSeconds > 0 ? parseFloat((components.length / durationSeconds).toFixed(2)) : 0
  const processingEfficiency =
    durationSeconds > 0
      ? parseFloat(((processingDuration / durationSeconds) * 100).toFixed(1))
      : 0

  const llmCallCost = 0.002
  const estimatedCost = parseFloat((llmCallsUsed * llmCallCost).toFixed(4))

  const performanceData = {
    duration: {
      total: durationSeconds,
      processing: processingDuration,
      setup: setupDuration,
      average: durationSeconds > 0 ? durationSeconds : 0,
    },
    efficiency: {
      findingsPerSecond,
      componentsPerSecond,
      processingEfficiency,
      throughput: totalFindings + totalThreats + totalComplianceGaps,
    },
    optimization: {
      llmCallsUsed,
      optimizationLevel,
      stagesCompleted,
      maxStages: 3,
      optimizationScore: (stagesCompleted / 3) * 100,
    },
    costs: {
      estimatedCost,
      llmCallCost,
      totalCalls: llmCallsUsed,
      costPerFinding:
        totalFindings > 0 ? parseFloat((estimatedCost / totalFindings).toFixed(6)) : 0,
    },
    quality: {
      totalFindings,
      criticalFindings,
      highFindings,
      findingsQuality:
        totalFindings > 0
          ? parseFloat((((criticalFindings + highFindings) / totalFindings) * 100).toFixed(1))
          : 0,
    },
  }

  const KpiTile = ({
    icon,
    label,
    value,
    suffix = '',
    color,
    sublabel,
  }: {
    icon: React.ReactNode
    label: string
    value: number | string
    suffix?: string
    color?: string
    sublabel: string
  }) => (
    <div className="kpi">
      <div className="flex items-center justify-between">
        <span className="kpi-label">{label}</span>
        {icon}
      </div>
      <div className="kpi-value" style={color ? { color } : undefined}>
        {value}
        {suffix}
      </div>
      <div className="text-2xs text-fg-subtle uppercase tracking-wider">{sublabel}</div>
    </div>
  )

  const renderMetricSection = (
    title: string,
    icon: React.ReactNode,
    data: any,
    sectionKey: string
  ) => {
    const isExpanded = expandedMetrics.has(sectionKey)

    return (
      <div className="panel">
        <button
          type="button"
          onClick={() => toggleMetric(sectionKey)}
          className="w-full text-left panel-header hover:bg-panel transition-colors"
        >
          <div className="flex items-center gap-2 normal-case tracking-normal">
            {isExpanded ? (
              <ChevronDownIcon className="h-3.5 w-3.5 text-fg-subtle" />
            ) : (
              <ChevronRightIcon className="h-3.5 w-3.5 text-fg-subtle" />
            )}
            {icon}
            <h3 className="text-xs font-semibold text-fg uppercase tracking-wider">{title}</h3>
          </div>
        </button>

        {isExpanded && (
          <div className="p-4 space-y-1.5">
            {Object.entries(data).map(([key, value]: [string, any]) => {
              const suffix =
                key.includes('rate') ||
                key.includes('score') ||
                key.includes('efficiency') ||
                key.includes('Efficiency')
                  ? '%'
                  : key.includes('duration') ||
                    key.toLowerCase().includes('total') ||
                    key.includes('average')
                  ? 's'
                  : key.toLowerCase().includes('cost')
                  ? ''
                  : ''
              const prefix = key.toLowerCase().includes('cost') ? '$' : ''
              const displayValue =
                typeof value === 'number'
                  ? value < 1
                    ? value.toFixed(4)
                    : value.toFixed(2)
                  : value

              return (
                <div key={key} className="flex justify-between items-center text-xs">
                  <span className="text-fg-muted capitalize">
                    {key.replace(/([A-Z])/g, ' $1').trim()}
                  </span>
                  <span className="font-medium text-fg font-mono tabular-nums">
                    {prefix}
                    {displayValue}
                    {suffix}
                  </span>
                </div>
              )
            })}
          </div>
        )}
      </div>
    )
  }

  const InsightRow = ({
    ok,
    info,
    children,
  }: {
    ok: boolean
    info?: boolean
    children: React.ReactNode
  }) => {
    const Icon = info ? ServerIcon : ok ? CheckCircleIcon : ExclamationTriangleIcon
    const color = info
      ? 'rgb(var(--accent))'
      : ok
      ? 'rgb(var(--ok))'
      : 'rgb(var(--warn))'
    return (
      <div className="flex items-start gap-2">
        <Icon className="h-3.5 w-3.5 flex-shrink-0 mt-0.5" style={{ color }} />
        <p className="text-xs text-fg-muted">{children}</p>
      </div>
    )
  }

  return (
    <div className="panel">
      <div className="panel-header">
        <span className="flex items-center gap-2">
          <ChartBarIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
          Performance transparency
        </span>
      </div>

      <div className="p-4 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
          <KpiTile
            icon={<ClockIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--accent))' }} />}
            label="Total duration"
            value={performanceData.duration.total.toFixed(1)}
            suffix="s"
            color={perfTone(performanceData.duration.total, { good: 30, warning: 60 })}
            sublabel="Processing time"
          />
          <KpiTile
            icon={<CpuChipIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--accent))' }} />}
            label="LLM calls"
            value={performanceData.optimization.llmCallsUsed}
            color={perfTone(performanceData.optimization.llmCallsUsed, { good: 3, warning: 5 })}
            sublabel="API calls used"
          />
          <KpiTile
            icon={<BoltIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--warn))' }} />}
            label="Optimization"
            value={performanceData.optimization.optimizationScore.toFixed(0)}
            suffix="%"
            color={perfTone(100 - performanceData.optimization.optimizationScore, {
              good: 20,
              warning: 50,
            })}
            sublabel="Efficiency score"
          />
          <KpiTile
            icon={
              <CurrencyDollarIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--ok))' }} />
            }
            label="Est. cost"
            value={`$${performanceData.costs.estimatedCost.toFixed(4)}`}
            color="rgb(var(--ok))"
            sublabel="LLM usage cost"
          />
        </div>

        <div className="panel">
          <div className="panel-body flex items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <SparklesIcon className="h-4 w-4" style={{ color: 'rgb(var(--accent))' }} />
              <div>
                <div className="text-xs font-semibold text-fg">Optimization level</div>
                <div className="text-2xs text-fg-muted">
                  {performanceData.optimization.stagesCompleted}/
                  {performanceData.optimization.maxStages} stages completed
                </div>
              </div>
            </div>
            <span className={`badge ${optimizationBadge(performanceData.optimization.optimizationLevel)}`}>
              {performanceData.optimization.optimizationLevel.toUpperCase()}
            </span>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {renderMetricSection(
            'Duration metrics',
            <ClockIcon className="h-4 w-4" style={{ color: 'rgb(var(--accent))' }} />,
            performanceData.duration,
            'duration'
          )}

          {renderMetricSection(
            'Efficiency metrics',
            <ChartBarIcon className="h-4 w-4" style={{ color: 'rgb(var(--ok))' }} />,
            performanceData.efficiency,
            'efficiency'
          )}

          {renderMetricSection(
            'Optimization metrics',
            <BoltIcon className="h-4 w-4" style={{ color: 'rgb(var(--warn))' }} />,
            performanceData.optimization,
            'optimization'
          )}

          {renderMetricSection(
            'Cost analysis',
            <CurrencyDollarIcon className="h-4 w-4" style={{ color: 'rgb(var(--ok))' }} />,
            performanceData.costs,
            'costs'
          )}
        </div>

        <div className="panel">
          <div className="panel-header">
            <span className="flex items-center gap-2">
              <InformationCircleIcon
                className="h-4 w-4"
                style={{ color: 'rgb(var(--accent))' }}
              />
              Performance insights
            </span>
          </div>
          <div className="panel-body space-y-2">
            <InsightRow ok={performanceData.duration.total <= 30}>
              Analysis completed in {performanceData.duration.total.toFixed(1)}s
              {performanceData.duration.total <= 30
                ? ' — excellent performance.'
                : ' — consider optimization for faster results.'}
            </InsightRow>
            <InsightRow ok={performanceData.optimization.llmCallsUsed <= 3}>
              Used {performanceData.optimization.llmCallsUsed} LLM calls
              {performanceData.optimization.llmCallsUsed <= 3
                ? ' — optimized for efficiency.'
                : ' — multiple calls may impact cost.'}
            </InsightRow>
            <InsightRow ok={performanceData.efficiency.findingsPerSecond >= 0.5}>
              Generated {performanceData.efficiency.findingsPerSecond} findings per second
              {performanceData.efficiency.findingsPerSecond >= 0.5
                ? ' — high throughput achieved.'
                : ' — throughput could be improved.'}
            </InsightRow>
            <InsightRow ok={false} info>
              Processing efficiency: {performanceData.efficiency.processingEfficiency}% of total
              time was active analysis.
            </InsightRow>
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <span className="flex items-center gap-2">
              <CheckCircleIcon className="h-4 w-4" style={{ color: 'rgb(var(--ok))' }} />
              Analysis quality
            </span>
          </div>
          <div className="panel-body grid grid-cols-1 md:grid-cols-3 gap-3">
            <div className="kpi">
              <div className="kpi-label">Total findings</div>
              <div className="kpi-value">{performanceData.quality.totalFindings}</div>
            </div>
            <div className="kpi">
              <div className="kpi-label">Critical issues</div>
              <div className="kpi-value" style={{ color: 'rgb(var(--crit))' }}>
                {performanceData.quality.criticalFindings}
              </div>
            </div>
            <div className="kpi">
              <div className="kpi-label">High-priority findings</div>
              <div className="kpi-value" style={{ color: 'rgb(var(--bad))' }}>
                {performanceData.quality.findingsQuality}%
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
