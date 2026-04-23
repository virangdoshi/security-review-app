'use client'

import React, { useState } from 'react'
import {
  ShieldCheckIcon,
  ExclamationTriangleIcon,
  CheckCircleIcon,
  XCircleIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  InformationCircleIcon,
  ClockIcon,
} from '@heroicons/react/24/outline'

interface ComplianceGapPanelProps {
  analysis: any
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
}

function statusBadge(status: string) {
  switch (status) {
    case 'compliant':
      return 'badge-ok'
    case 'partial':
      return 'badge-warn'
    case 'non-compliant':
      return 'badge-bad'
    default:
      return 'badge-neutral'
  }
}

function effortBadge(effort: string) {
  switch (effort) {
    case 'low':
      return 'badge-ok'
    case 'medium':
      return 'badge-warn'
    case 'high':
      return 'badge-bad'
    default:
      return 'badge-neutral'
  }
}

export default function ComplianceGapPanel({ analysis }: ComplianceGapPanelProps) {
  const [expandedGaps, setExpandedGaps] = useState<Set<string>>(new Set())

  const toggleGap = (id: string) => {
    const next = new Set(expandedGaps)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setExpandedGaps(next)
  }

  const complianceGaps = analysis?.compliance_gaps || []
  const nistGaps = complianceGaps.filter(
    (gap: any) => gap.function || gap.category?.includes('NIST')
  )
  const cisGaps = complianceGaps.filter(
    (gap: any) => gap.control_id || gap.category?.includes('CIS')
  )
  const totalGaps = complianceGaps.length
  const compliantCount = complianceGaps.filter(
    (gap: any) => gap.compliance_status === 'compliant'
  ).length
  const partialCount = complianceGaps.filter(
    (gap: any) => gap.compliance_status === 'partial'
  ).length
  const nonCompliantCount = complianceGaps.filter(
    (gap: any) => gap.compliance_status === 'non-compliant'
  ).length
  const complianceScore =
    totalGaps > 0 ? Math.round((compliantCount / totalGaps) * 100) : 100

  const scoreColor =
    complianceScore >= 80
      ? 'rgb(var(--ok))'
      : complianceScore >= 60
      ? 'rgb(var(--warn))'
      : 'rgb(var(--bad))'

  const StatTile = ({
    icon,
    label,
    value,
    suffix,
    valueColor,
    sublabel,
  }: {
    icon: React.ReactNode
    label: string
    value: number | string
    suffix?: string
    valueColor?: string
    sublabel?: string
  }) => (
    <div className="kpi">
      <div className="flex items-center justify-between">
        <span className="kpi-label">{label}</span>
        {icon}
      </div>
      <div className="kpi-value" style={valueColor ? { color: valueColor } : undefined}>
        {value}
        {suffix}
      </div>
      {sublabel && <div className="text-2xs text-fg-subtle">{sublabel}</div>}
    </div>
  )

  const renderGapCard = (gap: any, index: number) => {
    const gapId = gap.id || `gap-${index}`
    const isExpanded = expandedGaps.has(gapId)
    const StatusIcon =
      gap.compliance_status === 'compliant'
        ? CheckCircleIcon
        : gap.compliance_status === 'partial'
        ? ExclamationTriangleIcon
        : XCircleIcon
    const statusColor =
      gap.compliance_status === 'compliant'
        ? 'rgb(var(--ok))'
        : gap.compliance_status === 'partial'
        ? 'rgb(var(--warn))'
        : 'rgb(var(--bad))'

    return (
      <div key={gapId} className="panel">
        <button
          type="button"
          onClick={() => toggleGap(gapId)}
          className="w-full text-left p-3 hover:bg-panel-2 transition-colors"
        >
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2 min-w-0">
              {isExpanded ? (
                <ChevronDownIcon className="h-3.5 w-3.5 text-fg-subtle flex-shrink-0" />
              ) : (
                <ChevronRightIcon className="h-3.5 w-3.5 text-fg-subtle flex-shrink-0" />
              )}
              <StatusIcon className="h-4 w-4 flex-shrink-0" style={{ color: statusColor }} />
              <div className="min-w-0">
                <h4 className="text-sm font-medium text-fg truncate">
                  {gap.title || gap.category || `Compliance gap ${index + 1}`}
                </h4>
                <div className="flex items-center gap-2 mt-0.5 text-2xs text-fg-muted">
                  {gap.function && <span>NIST: {gap.function}</span>}
                  {gap.control_id && <span>CIS: {gap.control_id}</span>}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-1.5 flex-shrink-0">
              <span className={`badge ${statusBadge(gap.compliance_status)}`}>
                {gap.compliance_status?.toUpperCase() || 'UNKNOWN'}
              </span>
              {gap.implementation_effort && (
                <span className={`badge ${effortBadge(gap.implementation_effort)}`}>
                  {gap.implementation_effort.toUpperCase()} EFFORT
                </span>
              )}
            </div>
          </div>
        </button>

        {isExpanded && (
          <div className="border-t border-border p-4 space-y-3">
            {gap.description && (
              <section>
                <h5 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                  Description
                </h5>
                <p className="text-xs text-fg-muted">{gap.description}</p>
              </section>
            )}

            {gap.recommendation && (
              <section>
                <h5 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                  Recommendation
                </h5>
                <p className="text-xs text-fg-muted">{gap.recommendation}</p>
              </section>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <h5 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                  Compliance details
                </h5>
                <dl className="space-y-0.5 text-xs text-fg-muted">
                  {gap.function && (
                    <div>
                      <strong className="text-fg">Function:</strong> {gap.function}
                    </div>
                  )}
                  {gap.category && (
                    <div>
                      <strong className="text-fg">Category:</strong> {gap.category}
                    </div>
                  )}
                  {gap.control_id && (
                    <div>
                      <strong className="text-fg">Control ID:</strong> {gap.control_id}
                    </div>
                  )}
                  {gap.compliance_status && (
                    <div>
                      <strong className="text-fg">Status:</strong> {gap.compliance_status}
                    </div>
                  )}
                </dl>
              </div>

              <div>
                <h5 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                  Implementation
                </h5>
                <dl className="space-y-0.5 text-xs text-fg-muted">
                  {gap.implementation_effort && (
                    <div>
                      <strong className="text-fg">Effort:</strong> {gap.implementation_effort}
                    </div>
                  )}
                  {gap.priority && (
                    <div>
                      <strong className="text-fg">Priority:</strong> {gap.priority}
                    </div>
                  )}
                  {gap.estimated_cost && (
                    <div>
                      <strong className="text-fg">Cost:</strong> {gap.estimated_cost}
                    </div>
                  )}
                  {gap.timeline && (
                    <div>
                      <strong className="text-fg">Timeline:</strong> {gap.timeline}
                    </div>
                  )}
                </dl>
              </div>
            </div>

            {gap.evidence && (
              <section>
                <h5 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                  Evidence
                </h5>
                <p className="text-xs text-fg-muted italic">{gap.evidence}</p>
              </section>
            )}
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="panel">
      <div className="panel-header">
        <span className="flex items-center gap-2">
          <ShieldCheckIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
          Compliance gap analysis
        </span>
      </div>

      <div className="p-4 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <StatTile
            icon={<ShieldCheckIcon className="h-3.5 w-3.5 text-fg-subtle" />}
            label="Overall compliance"
            value={complianceScore}
            suffix="%"
            valueColor={scoreColor}
            sublabel={`${totalGaps} gaps identified`}
          />
          <StatTile
            icon={<CheckCircleIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--ok))' }} />}
            label="Compliant"
            value={compliantCount}
            valueColor="rgb(var(--ok))"
            sublabel={`${
              totalGaps > 0 ? Math.round((compliantCount / totalGaps) * 100) : 100
            }% of total`}
          />
          <StatTile
            icon={
              <ExclamationTriangleIcon
                className="h-3.5 w-3.5"
                style={{ color: 'rgb(var(--warn))' }}
              />
            }
            label="Partial"
            value={partialCount}
            valueColor="rgb(var(--warn))"
            sublabel={`${
              totalGaps > 0 ? Math.round((partialCount / totalGaps) * 100) : 0
            }% of total`}
          />
          <StatTile
            icon={<XCircleIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--bad))' }} />}
            label="Non-compliant"
            value={nonCompliantCount}
            valueColor="rgb(var(--bad))"
            sublabel={`${
              totalGaps > 0 ? Math.round((nonCompliantCount / totalGaps) * 100) : 0
            }% of total`}
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <FrameworkSummary
            icon={
              <InformationCircleIcon
                className="h-4 w-4"
                style={{ color: 'rgb(var(--accent))' }}
              />
            }
            title="NIST cybersecurity framework"
            count={nistGaps.length}
            items={nistGaps.slice(0, 3).map((g: any) => g.title || g.category)}
            rest={Math.max(0, nistGaps.length - 3)}
            accent="rgb(var(--accent))"
          />
          <FrameworkSummary
            icon={<ClockIcon className="h-4 w-4" style={{ color: 'rgb(var(--ok))' }} />}
            title="CIS controls"
            count={cisGaps.length}
            items={cisGaps.slice(0, 3).map((g: any) => g.title || `Control ${g.control_id}`)}
            rest={Math.max(0, cisGaps.length - 3)}
            accent="rgb(var(--ok))"
          />
        </div>

        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wider text-fg-subtle mb-2">
            Detailed compliance gaps
          </h3>
          <div className="space-y-2">
            {[...nistGaps, ...cisGaps].map((gap: any, index: number) =>
              renderGapCard(gap, index)
            )}
          </div>
        </div>

        {totalGaps === 0 && (
          <div className="text-center py-8">
            <CheckCircleIcon
              className="h-10 w-10 mx-auto mb-3"
              style={{ color: 'rgb(var(--ok))' }}
            />
            <p className="text-sm font-medium text-fg">No compliance gaps detected</p>
            <p className="text-xs text-fg-muted mt-1">
              Your system appears to be compliant with assessed frameworks.
            </p>
          </div>
        )}
      </div>
    </div>
  )
}

function FrameworkSummary({
  icon,
  title,
  count,
  items,
  rest,
  accent,
}: {
  icon: React.ReactNode
  title: string
  count: number
  items: string[]
  rest: number
  accent: string
}) {
  return (
    <div className="panel">
      <div className="panel-header">
        <span className="flex items-center gap-2">
          {icon}
          {title}
        </span>
        <span className="text-sm font-semibold tabular-nums" style={{ color: accent }}>
          {count}
        </span>
      </div>
      {items.length > 0 && (
        <div className="p-3 space-y-0.5">
          {items.map((item, i) => (
            <div key={i} className="text-xs text-fg-muted truncate">
              • {item}
            </div>
          ))}
          {rest > 0 && (
            <div className="text-xs text-fg-subtle">… and {rest} more</div>
          )}
        </div>
      )}
    </div>
  )
}
