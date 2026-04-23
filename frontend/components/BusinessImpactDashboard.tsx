'use client'

import React, { useState } from 'react'
import {
  CurrencyDollarIcon,
  BuildingOfficeIcon,
  ScaleIcon,
  ExclamationTriangleIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  ChartBarIcon,
  BriefcaseIcon,
  ShieldCheckIcon,
  ArrowTrendingDownIcon,
} from '@heroicons/react/24/outline'

interface BusinessImpactDashboardProps {
  analysis: any
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
}

function severityBadge(severity: string) {
  const s = (severity || '').toLowerCase()
  if (s === 'critical' || s === 'very_high') return 'badge-crit'
  if (s === 'high') return 'badge-bad'
  if (s === 'medium') return 'badge-warn'
  if (s === 'low' || s === 'very_low') return 'badge-ok'
  return 'badge-neutral'
}

function scoreColor(score: number) {
  if (score >= 8) return 'rgb(var(--crit))'
  if (score >= 6) return 'rgb(var(--bad))'
  if (score >= 4) return 'rgb(var(--warn))'
  return 'rgb(var(--ok))'
}

function impactIcon(type: string) {
  switch (type.toLowerCase()) {
    case 'financial':
      return <CurrencyDollarIcon className="h-4 w-4" style={{ color: 'rgb(var(--ok))' }} />
    case 'operational':
      return <BuildingOfficeIcon className="h-4 w-4" style={{ color: 'rgb(var(--accent))' }} />
    case 'compliance':
      return <ScaleIcon className="h-4 w-4" style={{ color: 'rgb(var(--accent))' }} />
    case 'reputational':
      return <ExclamationTriangleIcon className="h-4 w-4" style={{ color: 'rgb(var(--bad))' }} />
    default:
      return <ChartBarIcon className="h-4 w-4 text-fg-subtle" />
  }
}

export default function BusinessImpactDashboard({ analysis }: BusinessImpactDashboardProps) {
  const [expandedRisks, setExpandedRisks] = useState<Set<string>>(new Set())

  const toggleRisk = (id: string) => {
    const next = new Set(expandedRisks)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setExpandedRisks(next)
  }

  const detailedRisks = analysis?.detailed_risks || []
  const findings = analysis?.findings || []

  const financialImpacts: any[] = []
  const operationalImpacts: any[] = []
  const complianceImpacts: any[] = []
  const reputationalImpacts: any[] = []

  detailedRisks.forEach((risk: any) => {
    const businessImpact = risk.business_impact
    if (!businessImpact) return
    const baseRow = {
      riskId: risk.risk_id,
      riskTitle: risk.title,
      severity: risk.impact,
      riskScore: risk.risk_score,
    }
    if (businessImpact.financial_risk)
      financialImpacts.push({ ...baseRow, impact: businessImpact.financial_risk })
    if (businessImpact.operational_risk)
      operationalImpacts.push({ ...baseRow, impact: businessImpact.operational_risk })
    if (businessImpact.compliance_risk)
      complianceImpacts.push({ ...baseRow, impact: businessImpact.compliance_risk })
    if (businessImpact.reputational_risk)
      reputationalImpacts.push({ ...baseRow, impact: businessImpact.reputational_risk })
  })

  findings.forEach((finding: any) => {
    const impactAnalysis = finding.metadata?.impact_analysis
    if (!impactAnalysis) return
    const baseRow = {
      riskId: finding.id,
      riskTitle: finding.title,
      severity: finding.severity,
      riskScore:
        finding.metadata?.risk_classification === 'critical'
          ? 9
          : finding.metadata?.risk_classification === 'high'
          ? 7
          : 5,
    }
    if (impactAnalysis.financial)
      financialImpacts.push({ ...baseRow, impact: impactAnalysis.financial })
    if (impactAnalysis.compliance)
      complianceImpacts.push({ ...baseRow, impact: impactAnalysis.compliance })
    if (impactAnalysis.business_impact)
      operationalImpacts.push({ ...baseRow, impact: impactAnalysis.business_impact })
  })

  const overallScore = (impacts: any[]) =>
    impacts.length === 0
      ? 0
      : Math.round(impacts.reduce((sum, i) => sum + i.riskScore, 0) / impacts.length)

  const businessImpactData = {
    financialImpacts,
    operationalImpacts,
    complianceImpacts,
    reputationalImpacts,
    overallFinancialScore: overallScore(financialImpacts),
    overallOperationalScore: overallScore(operationalImpacts),
    overallComplianceScore: overallScore(complianceImpacts),
    overallReputationalScore: overallScore(reputationalImpacts),
  }

  const totalImpacts =
    financialImpacts.length +
    operationalImpacts.length +
    complianceImpacts.length +
    reputationalImpacts.length

  const criticalCount =
    financialImpacts.filter((i) => i.severity === 'critical' || i.severity === 'very_high').length +
    operationalImpacts.filter((i) => i.severity === 'critical' || i.severity === 'very_high')
      .length +
    complianceImpacts.filter((i) => i.severity === 'critical' || i.severity === 'very_high')
      .length +
    reputationalImpacts.filter((i) => i.severity === 'critical' || i.severity === 'very_high')
      .length

  const affectedAreas = [
    financialImpacts.length > 0,
    operationalImpacts.length > 0,
    complianceImpacts.length > 0,
    reputationalImpacts.length > 0,
  ].filter(Boolean).length

  const highestScore = Math.max(
    businessImpactData.overallFinancialScore,
    businessImpactData.overallOperationalScore,
    businessImpactData.overallComplianceScore,
    businessImpactData.overallReputationalScore
  )

  const renderImpactCard = (impact: any, type: string) => {
    const isExpanded = expandedRisks.has(impact.riskId)

    return (
      <div key={impact.riskId} className="panel">
        <button
          type="button"
          onClick={() => toggleRisk(impact.riskId)}
          className="w-full text-left p-3 hover:bg-panel-2 transition-colors"
        >
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2 min-w-0">
              {isExpanded ? (
                <ChevronDownIcon className="h-3.5 w-3.5 text-fg-subtle flex-shrink-0" />
              ) : (
                <ChevronRightIcon className="h-3.5 w-3.5 text-fg-subtle flex-shrink-0" />
              )}
              {impactIcon(type)}
              <div className="min-w-0">
                <h4 className="text-sm font-medium text-fg truncate">{impact.riskTitle}</h4>
                <div className="flex items-center gap-2 mt-0.5">
                  <span className={`badge ${severityBadge(impact.severity)}`}>
                    {impact.severity?.toUpperCase() || 'UNKNOWN'}
                  </span>
                  <span className="text-2xs text-fg-subtle">
                    Risk score <span className="font-mono tabular-nums">{impact.riskScore}</span>
                  </span>
                </div>
              </div>
            </div>
          </div>
        </button>

        {isExpanded && (
          <div className="border-t border-border p-3 space-y-3">
            <div>
              <h5 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                Impact description
              </h5>
              <p className="text-xs text-fg-muted">{impact.impact}</p>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <span className="font-medium text-fg">Risk score:</span>
                <span className="ml-1 text-fg-muted font-mono tabular-nums">
                  {impact.riskScore}/10
                </span>
              </div>
              <div>
                <span className="font-medium text-fg">Severity:</span>
                <span className="ml-1 text-fg-muted">{impact.severity}</span>
              </div>
            </div>
          </div>
        )}
      </div>
    )
  }

  const renderImpactSection = (
    title: string,
    type: string,
    impacts: any[],
    icon: React.ReactNode,
    score: number
  ) => {
    const critical = impacts.filter(
      (i) => i.severity === 'critical' || i.severity === 'very_high'
    ).length
    const high = impacts.filter((i) => i.severity === 'high').length

    return (
      <div className="panel">
        <div className="panel-header">
          <span className="flex items-center gap-2">
            {icon}
            {title}
          </span>
          <span className="flex items-baseline gap-1 normal-case tracking-normal">
            <span className="text-lg font-semibold tabular-nums" style={{ color: scoreColor(score) }}>
              {score}
            </span>
            <span className="text-2xs text-fg-subtle">/10</span>
          </span>
        </div>

        <div className="p-4 space-y-3">
          <div className="grid grid-cols-3 gap-2">
            <div className="panel p-2.5">
              <div className="text-2xs text-fg-subtle uppercase tracking-wider">Total</div>
              <div className="text-lg font-semibold text-fg tabular-nums">{impacts.length}</div>
            </div>
            <div className="panel p-2.5">
              <div className="text-2xs text-fg-subtle uppercase tracking-wider">Critical</div>
              <div
                className="text-lg font-semibold tabular-nums"
                style={{ color: 'rgb(var(--crit))' }}
              >
                {critical}
              </div>
            </div>
            <div className="panel p-2.5">
              <div className="text-2xs text-fg-subtle uppercase tracking-wider">High</div>
              <div className="text-lg font-semibold tabular-nums" style={{ color: 'rgb(var(--bad))' }}>
                {high}
              </div>
            </div>
          </div>

          <div className="space-y-2">
            {impacts.slice(0, 3).map((impact) => renderImpactCard(impact, type))}
            {impacts.length > 3 && (
              <div className="text-center text-2xs text-fg-subtle p-2 rounded bg-panel-2 border border-border">
                … and {impacts.length - 3} more {type.toLowerCase()} impacts
              </div>
            )}
          </div>

          {impacts.length === 0 && (
            <div className="text-center py-6">
              <ShieldCheckIcon
                className="h-8 w-8 mx-auto mb-2"
                style={{ color: 'rgb(var(--ok))' }}
              />
              <p className="text-sm font-medium text-fg">
                No {type.toLowerCase()} impacts detected
              </p>
              <p className="text-xs text-fg-muted mt-1">
                Minimal {type.toLowerCase()} risk exposure detected.
              </p>
            </div>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="panel">
        <div className="panel-header">
          <span className="flex items-center gap-2">
            <ChartBarIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
            Business impact analysis
          </span>
        </div>

        <div className="p-4">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="kpi">
              <div className="flex items-center justify-between">
                <span className="kpi-label">Overall risk</span>
                <ArrowTrendingDownIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--bad))' }} />
              </div>
              <div
                className="kpi-value"
                style={{ color: highestScore >= 8 ? 'rgb(var(--crit))' : 'rgb(var(--bad))' }}
              >
                {highestScore || 0}
              </div>
              <div className="text-2xs text-fg-subtle">Highest impact score</div>
            </div>
            <div className="kpi">
              <div className="flex items-center justify-between">
                <span className="kpi-label">Total impacts</span>
                <BriefcaseIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--accent))' }} />
              </div>
              <div className="kpi-value">{totalImpacts}</div>
              <div className="text-2xs text-fg-subtle">Across all categories</div>
            </div>
            <div className="kpi">
              <div className="flex items-center justify-between">
                <span className="kpi-label">Critical risks</span>
                <ExclamationTriangleIcon
                  className="h-3.5 w-3.5"
                  style={{ color: 'rgb(var(--crit))' }}
                />
              </div>
              <div className="kpi-value" style={{ color: 'rgb(var(--crit))' }}>
                {criticalCount}
              </div>
              <div className="text-2xs text-fg-subtle">Require immediate attention</div>
            </div>
            <div className="kpi">
              <div className="flex items-center justify-between">
                <span className="kpi-label">Affected areas</span>
                <ScaleIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--accent))' }} />
              </div>
              <div className="kpi-value">{affectedAreas}</div>
              <div className="text-2xs text-fg-subtle">Impact categories</div>
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        {renderImpactSection(
          'Financial impact',
          'financial',
          businessImpactData.financialImpacts,
          <CurrencyDollarIcon className="h-4 w-4" style={{ color: 'rgb(var(--ok))' }} />,
          businessImpactData.overallFinancialScore
        )}

        {renderImpactSection(
          'Operational impact',
          'operational',
          businessImpactData.operationalImpacts,
          <BuildingOfficeIcon className="h-4 w-4" style={{ color: 'rgb(var(--accent))' }} />,
          businessImpactData.overallOperationalScore
        )}

        {renderImpactSection(
          'Compliance impact',
          'compliance',
          businessImpactData.complianceImpacts,
          <ScaleIcon className="h-4 w-4" style={{ color: 'rgb(var(--accent))' }} />,
          businessImpactData.overallComplianceScore
        )}

        {renderImpactSection(
          'Reputational impact',
          'reputational',
          businessImpactData.reputationalImpacts,
          <ExclamationTriangleIcon className="h-4 w-4" style={{ color: 'rgb(var(--bad))' }} />,
          businessImpactData.overallReputationalScore
        )}
      </div>
    </div>
  )
}
