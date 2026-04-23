'use client'

import React, { useState } from 'react'
import {
  ClockIcon,
  CheckCircleIcon,
  ExclamationTriangleIcon,
  CalendarIcon,
  WrenchScrewdriverIcon,
  PlayIcon,
  ArrowPathIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  UserGroupIcon,
} from '@heroicons/react/24/outline'

interface RemediationTimelineProps {
  analysis: any
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
}

function priorityBadge(priority: string) {
  switch (priority) {
    case 'P0':
      return 'badge-crit'
    case 'P1':
      return 'badge-bad'
    case 'P2':
      return 'badge-warn'
    case 'P3':
      return 'badge-accent'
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

export default function RemediationTimeline({ analysis }: RemediationTimelineProps) {
  const [expandedActions, setExpandedActions] = useState<Set<string>>(new Set())

  const toggleAction = (id: string) => {
    const next = new Set(expandedActions)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setExpandedActions(next)
  }

  const detailedRisks = analysis?.detailed_risks || []
  const riskSummary = analysis?.risk_summary || {}
  const findings = analysis?.findings || []

  const extract = () => {
    if (riskSummary.remediation_roadmap) {
      return {
        immediate: riskSummary.remediation_roadmap.immediate || [],
        shortTerm: riskSummary.remediation_roadmap.short_term || [],
        longTerm: riskSummary.remediation_roadmap.long_term || [],
        topRisks: riskSummary.top_risks || [],
      }
    }

    const immediateActions: any[] = []
    const shortTermActions: any[] = []
    const longTermActions: any[] = []
    const topRisks: any[] = []

    detailedRisks.forEach((risk: any, index: number) => {
      const remediationPlan = risk.remediation_plan

      topRisks.push({
        id: risk.risk_id || `risk-${index}`,
        title: risk.title,
        description: risk.description,
        riskScore: risk.risk_score,
        priority: remediationPlan?.priority || 'P3',
        estimatedEffort: remediationPlan?.estimated_effort || 'medium',
        estimatedCost: remediationPlan?.estimated_cost || 'medium',
      })

      if (remediationPlan) {
        remediationPlan.immediate_actions?.forEach((action: string, actionIndex: number) => {
          immediateActions.push({
            id: `${risk.risk_id}-immediate-${actionIndex}`,
            action,
            riskTitle: risk.title,
            riskId: risk.risk_id,
            priority: remediationPlan.priority,
            estimatedEffort: remediationPlan.estimated_effort,
            estimatedCost: remediationPlan.estimated_cost,
            riskScore: risk.risk_score,
          })
        })
        remediationPlan.short_term_actions?.forEach((action: string, actionIndex: number) => {
          shortTermActions.push({
            id: `${risk.risk_id}-short-${actionIndex}`,
            action,
            riskTitle: risk.title,
            riskId: risk.risk_id,
            priority: remediationPlan.priority,
            estimatedEffort: remediationPlan.estimated_effort,
            estimatedCost: remediationPlan.estimated_cost,
            riskScore: risk.risk_score,
          })
        })
        remediationPlan.long_term_actions?.forEach((action: string, actionIndex: number) => {
          longTermActions.push({
            id: `${risk.risk_id}-long-${actionIndex}`,
            action,
            riskTitle: risk.title,
            riskId: risk.risk_id,
            priority: remediationPlan.priority,
            estimatedEffort: remediationPlan.estimated_effort,
            estimatedCost: remediationPlan.estimated_cost,
            riskScore: risk.risk_score,
          })
        })
      }
    })

    findings.forEach((finding: any, index: number) => {
      const recommendation = finding.recommendation
      if (!recommendation) return
      if (finding.severity === 'critical') {
        immediateActions.push({
          id: `finding-${index}-immediate`,
          action: recommendation,
          riskTitle: finding.title,
          riskId: finding.id,
          priority: finding.priority || 'P0',
          estimatedEffort: finding.metadata?.estimated_effort || 'high',
          estimatedCost: 'high',
          riskScore: 9,
        })
      } else if (finding.severity === 'high') {
        shortTermActions.push({
          id: `finding-${index}-short`,
          action: recommendation,
          riskTitle: finding.title,
          riskId: finding.id,
          priority: finding.priority || 'P1',
          estimatedEffort: finding.metadata?.estimated_effort || 'medium',
          estimatedCost: 'medium',
          riskScore: 7,
        })
      } else {
        longTermActions.push({
          id: `finding-${index}-long`,
          action: recommendation,
          riskTitle: finding.title,
          riskId: finding.id,
          priority: finding.priority || 'P2',
          estimatedEffort: finding.metadata?.estimated_effort || 'low',
          estimatedCost: 'low',
          riskScore: 5,
        })
      }
    })

    return {
      immediate: immediateActions,
      shortTerm: shortTermActions,
      longTerm: longTermActions,
      topRisks: topRisks.sort((a, b) => b.riskScore - a.riskScore).slice(0, 10),
    }
  }

  const remediationData = extract()

  const renderActionCard = (action: any) => {
    const isExpanded = expandedActions.has(action.id)

    return (
      <div key={action.id} className="panel">
        <button
          type="button"
          onClick={() => toggleAction(action.id)}
          className="w-full text-left p-3 hover:bg-panel-2 transition-colors"
        >
          <div className="flex items-start gap-2">
            {isExpanded ? (
              <ChevronDownIcon className="h-3.5 w-3.5 text-fg-subtle flex-shrink-0 mt-0.5" />
            ) : (
              <ChevronRightIcon className="h-3.5 w-3.5 text-fg-subtle flex-shrink-0 mt-0.5" />
            )}
            <div className="flex-1 min-w-0">
              <h4 className="text-sm font-medium text-fg">{action.action}</h4>
              <div className="flex items-center gap-1.5 mt-1 flex-wrap">
                <span className={`badge ${priorityBadge(action.priority)}`}>{action.priority}</span>
                <span className={`badge ${effortBadge(action.estimatedEffort)}`}>
                  {action.estimatedEffort} effort
                </span>
                <span className="text-2xs text-fg-subtle">
                  Risk <span className="font-mono tabular-nums">{action.riskScore}</span>
                </span>
              </div>
            </div>
          </div>
        </button>

        {isExpanded && (
          <div className="border-t border-border p-3 space-y-2">
            <div>
              <h5 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                Related risk
              </h5>
              <p className="text-xs text-fg-muted">{action.riskTitle}</p>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <span className="text-fg">Estimated effort:</span>{' '}
                <span className="text-fg-muted">{action.estimatedEffort?.toUpperCase()}</span>
              </div>
              <div>
                <span className="text-fg">Estimated cost:</span>{' '}
                <span className="text-fg-muted">{action.estimatedCost?.toUpperCase()}</span>
              </div>
            </div>
          </div>
        )}
      </div>
    )
  }

  const renderTimelinePhase = (
    title: string,
    subtitle: string,
    actions: any[],
    icon: React.ReactNode
  ) => {
    const highPriority = actions.filter((a) => a.priority === 'P0' || a.priority === 'P1').length
    const highEffort = actions.filter((a) => a.estimatedEffort === 'high').length
    const criticalRisk = actions.filter((a) => a.riskScore >= 8).length

    return (
      <div className="panel">
        <div className="panel-header">
          <span className="flex items-center gap-2">
            {icon}
            {title}
          </span>
          <span className="text-sm font-semibold text-fg tabular-nums normal-case tracking-normal">
            {actions.length} actions
          </span>
        </div>

        <div className="p-4 space-y-3">
          <p className="text-xs text-fg-muted -mt-1">{subtitle}</p>

          <div className="grid grid-cols-3 gap-2">
            <div className="panel p-2.5">
              <div className="text-2xs text-fg-subtle uppercase tracking-wider">High priority</div>
              <div className="text-lg font-semibold tabular-nums" style={{ color: 'rgb(var(--bad))' }}>
                {highPriority}
              </div>
            </div>
            <div className="panel p-2.5">
              <div className="text-2xs text-fg-subtle uppercase tracking-wider">High effort</div>
              <div
                className="text-lg font-semibold tabular-nums"
                style={{ color: 'rgb(var(--warn))' }}
              >
                {highEffort}
              </div>
            </div>
            <div className="panel p-2.5">
              <div className="text-2xs text-fg-subtle uppercase tracking-wider">Critical risks</div>
              <div
                className="text-lg font-semibold tabular-nums"
                style={{ color: 'rgb(var(--crit))' }}
              >
                {criticalRisk}
              </div>
            </div>
          </div>

          <div className="space-y-2">
            {actions.slice(0, 3).map((action) => renderActionCard(action))}
            {actions.length > 3 && (
              <div className="text-center text-2xs text-fg-subtle p-2 rounded bg-panel-2 border border-border">
                … and {actions.length - 3} more actions
              </div>
            )}
          </div>

          {actions.length === 0 && (
            <div className="text-center py-6">
              <CheckCircleIcon
                className="h-8 w-8 mx-auto mb-2"
                style={{ color: 'rgb(var(--ok))' }}
              />
              <p className="text-sm font-medium text-fg">No {title.toLowerCase()} needed</p>
              <p className="text-xs text-fg-muted mt-1">Great job on proactive security.</p>
            </div>
          )}
        </div>
      </div>
    )
  }

  const totalActions =
    remediationData.immediate.length +
    remediationData.shortTerm.length +
    remediationData.longTerm.length

  return (
    <div className="space-y-4">
      <div className="panel">
        <div className="panel-header">
          <span className="flex items-center gap-2">
            <WrenchScrewdriverIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
            Remediation timeline
          </span>
        </div>

        <div className="p-4 grid grid-cols-1 md:grid-cols-4 gap-3">
          <div className="kpi">
            <div className="flex items-center justify-between">
              <span className="kpi-label">Total actions</span>
              <ClockIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--accent))' }} />
            </div>
            <div className="kpi-value">{totalActions}</div>
            <div className="text-2xs text-fg-subtle">Across all phases</div>
          </div>
          <div className="kpi">
            <div className="flex items-center justify-between">
              <span className="kpi-label">Immediate</span>
              <PlayIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--bad))' }} />
            </div>
            <div className="kpi-value" style={{ color: 'rgb(var(--bad))' }}>
              {remediationData.immediate.length}
            </div>
            <div className="text-2xs text-fg-subtle">0–30 days</div>
          </div>
          <div className="kpi">
            <div className="flex items-center justify-between">
              <span className="kpi-label">Short-term</span>
              <ArrowPathIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--warn))' }} />
            </div>
            <div className="kpi-value" style={{ color: 'rgb(var(--warn))' }}>
              {remediationData.shortTerm.length}
            </div>
            <div className="text-2xs text-fg-subtle">30–90 days</div>
          </div>
          <div className="kpi">
            <div className="flex items-center justify-between">
              <span className="kpi-label">Long-term</span>
              <CalendarIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--accent))' }} />
            </div>
            <div className="kpi-value" style={{ color: 'rgb(var(--accent))' }}>
              {remediationData.longTerm.length}
            </div>
            <div className="text-2xs text-fg-subtle">90+ days</div>
          </div>
        </div>
      </div>

      {remediationData.topRisks.length > 0 && (
        <div className="panel">
          <div className="panel-header">
            <span className="flex items-center gap-2">
              <ExclamationTriangleIcon
                className="w-4 h-4"
                style={{ color: 'rgb(var(--bad))' }}
              />
              Top risks driving remediation
            </span>
          </div>
          <div className="p-4 grid grid-cols-1 md:grid-cols-2 gap-2">
            {remediationData.topRisks.slice(0, 6).map((risk: any) => (
              <div key={risk.id} className="panel p-3">
                <div className="flex items-center justify-between mb-1.5 gap-2">
                  <h4 className="text-sm font-medium text-fg truncate">{risk.title}</h4>
                  <span className={`badge ${priorityBadge(risk.priority)}`}>{risk.priority}</span>
                </div>
                <div className="flex items-center justify-between text-2xs text-fg-subtle">
                  <span>
                    Risk score{' '}
                    <span className="font-mono tabular-nums text-fg">{risk.riskScore}</span>
                  </span>
                  <span>{risk.estimatedEffort} effort</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3">
        {renderTimelinePhase(
          'Immediate actions',
          'Address critical risks (0–30 days)',
          remediationData.immediate,
          <PlayIcon className="h-4 w-4" style={{ color: 'rgb(var(--bad))' }} />
        )}
        {renderTimelinePhase(
          'Short-term actions',
          'Build security improvements (30–90 days)',
          remediationData.shortTerm,
          <ArrowPathIcon className="h-4 w-4" style={{ color: 'rgb(var(--warn))' }} />
        )}
        {renderTimelinePhase(
          'Long-term actions',
          'Strategic security initiatives (90+ days)',
          remediationData.longTerm,
          <CalendarIcon className="h-4 w-4" style={{ color: 'rgb(var(--accent))' }} />
        )}
      </div>

      <div className="panel">
        <div className="panel-header">
          <span className="flex items-center gap-2">
            <UserGroupIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
            Resource requirements
          </span>
        </div>
        <div className="p-4 grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <h4 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
              Team requirements
            </h4>
            <ul className="space-y-0.5 text-xs text-fg-muted">
              <li>• Security engineers: 2–3 FTE</li>
              <li>• DevOps engineers: 1–2 FTE</li>
              <li>• Product owners: 1 FTE</li>
              <li>• QA engineers: 1–2 FTE</li>
            </ul>
          </div>
          <div>
            <h4 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
              Budget estimates
            </h4>
            <ul className="space-y-0.5 text-xs text-fg-muted">
              <li>• Immediate: $50K – $100K</li>
              <li>• Short-term: $100K – $250K</li>
              <li>• Long-term: $250K – $500K</li>
              <li>• Total: $400K – $850K</li>
            </ul>
          </div>
          <div>
            <h4 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
              Tools &amp; technologies
            </h4>
            <ul className="space-y-0.5 text-xs text-fg-muted">
              <li>• SAST / DAST tools</li>
              <li>• SIEM enhancement</li>
              <li>• Access management</li>
              <li>• Monitoring systems</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  )
}
