'use client'

import React, { useState } from 'react'
import { 
  ClockIcon, 
  CheckCircleIcon, 
  ExclamationTriangleIcon,
  CalendarIcon,
  CurrencyDollarIcon,
  WrenchScrewdriverIcon,
  PlayIcon,
  ArrowPathIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  UserGroupIcon
} from '@heroicons/react/24/outline'

interface RemediationTimelineProps {
  analysis: any
  darkMode?: boolean
}

export default function RemediationTimeline({ analysis, darkMode = false }: RemediationTimelineProps) {
  const [expandedActions, setExpandedActions] = useState<Set<string>>(new Set())

  const toggleAction = (actionId: string) => {
    const newExpanded = new Set(expandedActions)
    if (newExpanded.has(actionId)) {
      newExpanded.delete(actionId)
    } else {
      newExpanded.add(actionId)
    }
    setExpandedActions(newExpanded)
  }

  const getPriorityColor = (priority: string) => {
    switch (priority) {
      case 'P0': return 'bg-red-100 text-red-800 border-red-200'
      case 'P1': return 'bg-orange-100 text-orange-800 border-orange-200'
      case 'P2': return 'bg-yellow-100 text-yellow-800 border-yellow-200'
      case 'P3': return 'bg-blue-100 text-blue-800 border-blue-200'
      default: return 'bg-gray-100 text-gray-800 border-gray-200'
    }
  }

  const getEffortColor = (effort: string) => {
    switch (effort) {
      case 'low': return 'text-green-600 bg-green-50'
      case 'medium': return 'text-yellow-600 bg-yellow-50'
      case 'high': return 'text-red-600 bg-red-50'
      default: return 'text-gray-600 bg-gray-50'
    }
  }

  const getTimelineIcon = (phase: string) => {
    switch (phase) {
      case 'immediate': return <PlayIcon className="h-5 w-5 text-red-500" />
      case 'short_term': return <ArrowPathIcon className="h-5 w-5 text-yellow-500" />
      case 'long_term': return <CalendarIcon className="h-5 w-5 text-blue-500" />
      default: return <ClockIcon className="h-5 w-5 text-gray-500" />
    }
  }

  // Extract remediation data from analysis
  const extractRemediationData = () => {
    const detailedRisks = analysis?.detailed_risks || []
    const riskSummary = analysis?.risk_summary || {}
    const findings = analysis?.findings || []

    // Extract from risk summary (if available from backend)
    if (riskSummary.remediation_roadmap) {
      return {
        immediate: riskSummary.remediation_roadmap.immediate || [],
        shortTerm: riskSummary.remediation_roadmap.short_term || [],
        longTerm: riskSummary.remediation_roadmap.long_term || [],
        topRisks: riskSummary.top_risks || []
      }
    }

    // Extract from detailed risks
    const immediateActions: any[] = []
    const shortTermActions: any[] = []
    const longTermActions: any[] = []
    const topRisks: any[] = []

    detailedRisks.forEach((risk: any, index: number) => {
      const remediationPlan = risk.remediation_plan
      
      // Add to top risks
      topRisks.push({
        id: risk.risk_id || `risk-${index}`,
        title: risk.title,
        description: risk.description,
        riskScore: risk.risk_score,
        priority: remediationPlan?.priority || 'P3',
        estimatedEffort: remediationPlan?.estimated_effort || 'medium',
        estimatedCost: remediationPlan?.estimated_cost || 'medium'
      })

      // Extract actions by timeline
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
            riskScore: risk.risk_score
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
            riskScore: risk.risk_score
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
            riskScore: risk.risk_score
          })
        })
      }
    })

    // Extract from findings as fallback
    findings.forEach((finding: any, index: number) => {
      const recommendation = finding.recommendation
      if (recommendation) {
        // Categorize based on severity
        if (finding.severity === 'critical') {
          immediateActions.push({
            id: `finding-${index}-immediate`,
            action: recommendation,
            riskTitle: finding.title,
            riskId: finding.id,
            priority: finding.priority || 'P0',
            estimatedEffort: finding.metadata?.estimated_effort || 'high',
            estimatedCost: 'high',
            riskScore: 9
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
            riskScore: 7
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
            riskScore: 5
          })
        }
      }
    })

    return {
      immediate: immediateActions,
      shortTerm: shortTermActions,
      longTerm: longTermActions,
      topRisks: topRisks.sort((a, b) => b.riskScore - a.riskScore).slice(0, 10)
    }
  }

  const remediationData = extractRemediationData()

  const renderActionCard = (action: any, phase: string) => {
    const isExpanded = expandedActions.has(action.id)
    
    return (
      <div key={action.id} className={`border rounded-lg ${darkMode ? 'bg-zinc-800 border-zinc-700' : 'bg-white border-gray-200'}`}>
        <div 
          className="p-4 cursor-pointer hover:bg-gray-50 dark:hover:bg-zinc-700 transition-colors"
          onClick={() => toggleAction(action.id)}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              {isExpanded ? 
                <ChevronDownIcon className="h-5 w-5 text-gray-500" /> : 
                <ChevronRightIcon className="h-5 w-5 text-gray-500" />
              }
              <div className="flex-1">
                <h4 className="font-medium text-gray-900 dark:text-white">
                  {action.action}
                </h4>
                <div className="flex items-center space-x-2 mt-1">
                  <span className={`px-2 py-1 text-xs font-medium rounded ${getPriorityColor(action.priority)}`}>
                    {action.priority}
                  </span>
                  <span className={`px-2 py-1 text-xs font-medium rounded ${getEffortColor(action.estimatedEffort)}`}>
                    {action.estimatedEffort} effort
                  </span>
                  <span className="text-xs text-gray-500 dark:text-gray-400">
                    Risk Score: {action.riskScore}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>

        {isExpanded && (
          <div className="border-t border-gray-200 dark:border-zinc-700 p-4">
            <div className="space-y-3">
              <div>
                <h5 className="text-sm font-medium text-gray-900 dark:text-white mb-2">Related Risk</h5>
                <p className="text-sm text-gray-600 dark:text-gray-300">
                  {action.riskTitle}
                </p>
              </div>
              
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <span className="font-medium text-gray-900 dark:text-white">Estimated Effort:</span>
                  <span className={`ml-2 ${getEffortColor(action.estimatedEffort)}`}>
                    {action.estimatedEffort?.toUpperCase()}
                  </span>
                </div>
                <div>
                  <span className="font-medium text-gray-900 dark:text-white">Estimated Cost:</span>
                  <span className="ml-2 text-gray-600 dark:text-gray-300">
                    {action.estimatedCost?.toUpperCase()}
                  </span>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    )
  }

  const renderTimelinePhase = (title: string, subtitle: string, actions: any[], phase: string, icon: React.ReactNode) => {
    const highPriorityCount = actions.filter(action => action.priority === 'P0' || action.priority === 'P1').length
    const totalEffort = actions.filter(action => action.estimatedEffort === 'high').length

    return (
      <div className={`rounded-lg border p-6 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-gray-200'}`}>
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center space-x-3">
            {icon}
            <div>
              <h3 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                {title}
              </h3>
              <p className="text-sm text-gray-500 dark:text-gray-400">
                {subtitle}
              </p>
            </div>
          </div>
          <div className="text-right">
            <div className="text-2xl font-bold text-gray-900 dark:text-white">
              {actions.length}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">actions</div>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-4 mb-4">
          <div className={`p-3 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="text-lg font-bold text-red-600">
              {highPriorityCount}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">High Priority</div>
          </div>
          <div className={`p-3 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="text-lg font-bold text-orange-600">
              {totalEffort}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">High Effort</div>
          </div>
          <div className={`p-3 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="text-lg font-bold text-blue-600">
              {actions.filter(a => a.riskScore >= 8).length}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">Critical Risks</div>
          </div>
        </div>

        <div className="space-y-3">
          {actions.slice(0, 3).map((action) => renderActionCard(action, phase))}
          {actions.length > 3 && (
            <div className={`text-center p-3 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
              <p className="text-sm text-gray-500 dark:text-gray-400">
                ... and {actions.length - 3} more actions
              </p>
            </div>
          )}
        </div>

        {actions.length === 0 && (
          <div className={`text-center py-8 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
            <CheckCircleIcon className="h-12 w-12 mx-auto mb-4 text-green-500" />
            <p className="text-lg font-medium">No {title.toLowerCase()} actions needed</p>
            <p className="text-sm mt-2">Great job on proactive security!</p>
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Remediation Overview */}
      <div className={`rounded-lg border p-6 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-gray-200'}`}>
        <h2 className={`text-xl font-bold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
          <WrenchScrewdriverIcon className="h-6 w-6 text-indigo-500" />
          Remediation Timeline
        </h2>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Total Actions</span>
              <ClockIcon className="h-4 w-4 text-blue-500" />
            </div>
            <div className="text-2xl font-bold text-gray-900 dark:text-white">
              {remediationData.immediate.length + remediationData.shortTerm.length + remediationData.longTerm.length}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">Across all phases</div>
          </div>

          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Immediate</span>
              <PlayIcon className="h-4 w-4 text-red-500" />
            </div>
            <div className="text-2xl font-bold text-red-600">
              {remediationData.immediate.length}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">0-30 days</div>
          </div>

          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Short-term</span>
              <ArrowPathIcon className="h-4 w-4 text-yellow-500" />
            </div>
            <div className="text-2xl font-bold text-yellow-600">
              {remediationData.shortTerm.length}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">30-90 days</div>
          </div>

          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Long-term</span>
              <CalendarIcon className="h-4 w-4 text-blue-500" />
            </div>
            <div className="text-2xl font-bold text-blue-600">
              {remediationData.longTerm.length}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">90+ days</div>
          </div>
        </div>
      </div>

      {/* Top Risks Driving Remediation */}
      {remediationData.topRisks.length > 0 && (
        <div className={`rounded-lg border p-6 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-gray-200'}`}>
          <h3 className={`text-lg font-semibold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            <ExclamationTriangleIcon className="h-5 w-5 text-red-500" />
            Top Risks Driving Remediation
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {remediationData.topRisks.slice(0, 6).map((risk: any, index: number) => (
              <div key={risk.id} className={`p-3 rounded-lg border ${darkMode ? 'bg-zinc-800 border-zinc-700' : 'bg-gray-50 border-gray-200'}`}>
                <div className="flex items-center justify-between mb-2">
                  <h4 className="font-medium text-gray-900 dark:text-white text-sm">
                    {risk.title}
                  </h4>
                  <span className={`px-2 py-1 text-xs font-medium rounded ${getPriorityColor(risk.priority)}`}>
                    {risk.priority}
                  </span>
                </div>
                <div className="flex items-center justify-between text-xs text-gray-500 dark:text-gray-400">
                  <span>Risk Score: {risk.riskScore}</span>
                  <span>{risk.estimatedEffort} effort</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Timeline Phases */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {renderTimelinePhase(
          'Immediate Actions',
          'Address critical risks (0-30 days)',
          remediationData.immediate,
          'immediate',
          <PlayIcon className="h-5 w-5 text-red-500" />
        )}

        {renderTimelinePhase(
          'Short-term Actions',
          'Build security improvements (30-90 days)',
          remediationData.shortTerm,
          'short_term',
          <ArrowPathIcon className="h-5 w-5 text-yellow-500" />
        )}

        {renderTimelinePhase(
          'Long-term Actions',
          'Strategic security initiatives (90+ days)',
          remediationData.longTerm,
          'long_term',
          <CalendarIcon className="h-5 w-5 text-blue-500" />
        )}
      </div>

      {/* Resource Requirements */}
      <div className={`rounded-lg border p-6 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-gray-200'}`}>
        <h3 className={`text-lg font-semibold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
          <UserGroupIcon className="h-5 w-5 text-blue-500" />
          Resource Requirements
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <h4 className="font-medium text-gray-900 dark:text-white mb-2">Team Requirements</h4>
            <div className="space-y-2 text-sm text-gray-600 dark:text-gray-300">
              <div>• Security Engineers: 2-3 FTE</div>
              <div>• DevOps Engineers: 1-2 FTE</div>
              <div>• Product Owners: 1 FTE</div>
              <div>• QA Engineers: 1-2 FTE</div>
            </div>
          </div>
          
          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <h4 className="font-medium text-gray-900 dark:text-white mb-2">Budget Estimates</h4>
            <div className="space-y-2 text-sm text-gray-600 dark:text-gray-300">
              <div>• Immediate: $50K - $100K</div>
              <div>• Short-term: $100K - $250K</div>
              <div>• Long-term: $250K - $500K</div>
              <div>• Total: $400K - $850K</div>
            </div>
          </div>
          
          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <h4 className="font-medium text-gray-900 dark:text-white mb-2">Tools & Technologies</h4>
            <div className="space-y-2 text-sm text-gray-600 dark:text-gray-300">
              <div>• SAST/DAST Tools</div>
              <div>• SIEM Enhancement</div>
              <div>• Access Management</div>
              <div>• Monitoring Systems</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
