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
  ArrowTrendingDownIcon
} from '@heroicons/react/24/outline'

interface BusinessImpactDashboardProps {
  analysis: any
  darkMode?: boolean
}

export default function BusinessImpactDashboard({ analysis, darkMode = false }: BusinessImpactDashboardProps) {
  const [expandedRisks, setExpandedRisks] = useState<Set<string>>(new Set())

  const toggleRisk = (riskId: string) => {
    const newExpanded = new Set(expandedRisks)
    if (newExpanded.has(riskId)) {
      newExpanded.delete(riskId)
    } else {
      newExpanded.add(riskId)
    }
    setExpandedRisks(newExpanded)
  }

  const getImpactLevelColor = (level: string) => {
    switch (level.toLowerCase()) {
      case 'critical':
      case 'very_high':
        return 'text-red-600 bg-red-50 border-red-200'
      case 'high':
        return 'text-orange-600 bg-orange-50 border-orange-200'
      case 'medium':
        return 'text-yellow-600 bg-yellow-50 border-yellow-200'
      case 'low':
      case 'very_low':
        return 'text-green-600 bg-green-50 border-green-200'
      default:
        return 'text-gray-600 bg-gray-50 border-gray-200'
    }
  }

  const getImpactIcon = (type: string) => {
    switch (type.toLowerCase()) {
      case 'financial': return <CurrencyDollarIcon className="h-4 w-4 text-green-500" />
      case 'operational': return <BuildingOfficeIcon className="h-4 w-4 text-blue-500" />
      case 'compliance': return <ScaleIcon className="h-4 w-4 text-purple-500" />
      case 'reputational': return <ExclamationTriangleIcon className="h-4 w-4 text-red-500" />
      default: return <ChartBarIcon className="h-4 w-4 text-gray-500" />
    }
  }

  // Extract business impact data from analysis
  const extractBusinessImpactData = () => {
    const detailedRisks = analysis?.detailed_risks || []
    const findings = analysis?.findings || []
    
    // Aggregate business impact by type
    const financialImpacts: any[] = []
    const operationalImpacts: any[] = []
    const complianceImpacts: any[] = []
    const reputationalImpacts: any[] = []

    // Extract from detailed risks
    detailedRisks.forEach((risk: any) => {
      const businessImpact = risk.business_impact
      if (businessImpact) {
        if (businessImpact.financial_risk) {
          financialImpacts.push({
            riskId: risk.risk_id,
            riskTitle: risk.title,
            impact: businessImpact.financial_risk,
            severity: risk.impact,
            riskScore: risk.risk_score
          })
        }
        if (businessImpact.operational_risk) {
          operationalImpacts.push({
            riskId: risk.risk_id,
            riskTitle: risk.title,
            impact: businessImpact.operational_risk,
            severity: risk.impact,
            riskScore: risk.risk_score
          })
        }
        if (businessImpact.compliance_risk) {
          complianceImpacts.push({
            riskId: risk.risk_id,
            riskTitle: risk.title,
            impact: businessImpact.compliance_risk,
            severity: risk.impact,
            riskScore: risk.risk_score
          })
        }
        if (businessImpact.reputational_risk) {
          reputationalImpacts.push({
            riskId: risk.risk_id,
            riskTitle: risk.title,
            impact: businessImpact.reputational_risk,
            severity: risk.impact,
            riskScore: risk.risk_score
          })
        }
      }
    })

    // Extract from findings metadata
    findings.forEach((finding: any) => {
      const impactAnalysis = finding.metadata?.impact_analysis
      if (impactAnalysis) {
        if (impactAnalysis.financial) {
          financialImpacts.push({
            riskId: finding.id,
            riskTitle: finding.title,
            impact: impactAnalysis.financial,
            severity: finding.severity,
            riskScore: finding.metadata?.risk_classification === 'critical' ? 9 : 
                      finding.metadata?.risk_classification === 'high' ? 7 : 5
          })
        }
        if (impactAnalysis.compliance) {
          complianceImpacts.push({
            riskId: finding.id,
            riskTitle: finding.title,
            impact: impactAnalysis.compliance,
            severity: finding.severity,
            riskScore: finding.metadata?.risk_classification === 'critical' ? 9 : 
                      finding.metadata?.risk_classification === 'high' ? 7 : 5
          })
        }
        if (impactAnalysis.business_impact) {
          operationalImpacts.push({
            riskId: finding.id,
            riskTitle: finding.title,
            impact: impactAnalysis.business_impact,
            severity: finding.severity,
            riskScore: finding.metadata?.risk_classification === 'critical' ? 9 : 
                      finding.metadata?.risk_classification === 'high' ? 7 : 5
          })
        }
      }
    })

    // Calculate overall impact scores
    const calculateOverallScore = (impacts: any[]) => {
      if (impacts.length === 0) return 0
      return Math.round(impacts.reduce((sum, impact) => sum + impact.riskScore, 0) / impacts.length)
    }

    return {
      financialImpacts,
      operationalImpacts,
      complianceImpacts,
      reputationalImpacts,
      overallFinancialScore: calculateOverallScore(financialImpacts),
      overallOperationalScore: calculateOverallScore(operationalImpacts),
      overallComplianceScore: calculateOverallScore(complianceImpacts),
      overallReputationalScore: calculateOverallScore(reputationalImpacts)
    }
  }

  const businessImpactData = extractBusinessImpactData()

  const renderImpactCard = (impact: any, type: string, index: number) => {
    const isExpanded = expandedRisks.has(impact.riskId)
    
    return (
      <div key={impact.riskId} className={`border rounded-lg ${darkMode ? 'bg-zinc-800 border-zinc-700' : 'bg-white border-gray-200'}`}>
        <div 
          className="p-4 cursor-pointer hover:bg-gray-50 dark:hover:bg-zinc-700 transition-colors"
          onClick={() => toggleRisk(impact.riskId)}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              {isExpanded ? 
                <ChevronDownIcon className="h-5 w-5 text-gray-500" /> : 
                <ChevronRightIcon className="h-5 w-5 text-gray-500" />
              }
              {getImpactIcon(type)}
              <div>
                <h4 className="font-medium text-gray-900 dark:text-white">
                  {impact.riskTitle}
                </h4>
                <div className="flex items-center space-x-2 mt-1">
                  <span className={`px-2 py-1 text-xs font-medium rounded ${getImpactLevelColor(impact.severity)}`}>
                    {impact.severity?.toUpperCase() || 'UNKNOWN'}
                  </span>
                  <span className="text-xs text-gray-500 dark:text-gray-400">
                    Risk Score: {impact.riskScore}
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
                <h5 className="text-sm font-medium text-gray-900 dark:text-white mb-2">Impact Description</h5>
                <p className="text-sm text-gray-600 dark:text-gray-300">
                  {impact.impact}
                </p>
              </div>
              
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <span className="font-medium text-gray-900 dark:text-white">Risk Score:</span>
                  <span className="ml-2 text-gray-600 dark:text-gray-300">{impact.riskScore}/10</span>
                </div>
                <div>
                  <span className="font-medium text-gray-900 dark:text-white">Severity:</span>
                  <span className="ml-2 text-gray-600 dark:text-gray-300">{impact.severity}</span>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    )
  }

  const renderImpactSection = (title: string, type: string, impacts: any[], icon: React.ReactNode, score: number) => {
    const criticalCount = impacts.filter(impact => impact.severity === 'critical' || impact.severity === 'very_high').length
    const highCount = impacts.filter(impact => impact.severity === 'high').length
    
    return (
      <div className={`rounded-lg border p-6 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-gray-200'}`}>
        <div className="flex items-center justify-between mb-4">
          <h3 className={`text-lg font-semibold flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            {icon}
            {title}
          </h3>
          <div className="flex items-center space-x-2">
            <div className={`text-2xl font-bold ${
              score >= 8 ? 'text-red-600' :
              score >= 6 ? 'text-orange-600' :
              score >= 4 ? 'text-yellow-600' :
              'text-green-600'
            }`}>
              {score}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">/10</div>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-4 mb-4">
          <div className={`p-3 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="text-lg font-bold text-gray-900 dark:text-white">
              {impacts.length}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">Total Impacts</div>
          </div>
          <div className={`p-3 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="text-lg font-bold text-red-600">
              {criticalCount}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">Critical</div>
          </div>
          <div className={`p-3 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="text-lg font-bold text-orange-600">
              {highCount}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">High</div>
          </div>
        </div>

        <div className="space-y-3">
          {impacts.slice(0, 3).map((impact, index) => renderImpactCard(impact, type, index))}
          {impacts.length > 3 && (
            <div className={`text-center p-3 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
              <p className="text-sm text-gray-500 dark:text-gray-400">
                ... and {impacts.length - 3} more {type.toLowerCase()} impacts
              </p>
            </div>
          )}
        </div>

        {impacts.length === 0 && (
          <div className={`text-center py-8 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
            <ShieldCheckIcon className="h-12 w-12 mx-auto mb-4 text-green-500" />
            <p className="text-lg font-medium">No {type.toLowerCase()} impacts detected</p>
            <p className="text-sm mt-2">Your system appears to have minimal {type.toLowerCase()} risk exposure.</p>
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Overall Business Impact Summary */}
      <div className={`rounded-lg border p-6 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-gray-200'}`}>
        <h2 className={`text-xl font-bold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
          <ChartBarIcon className="h-6 w-6 text-indigo-500" />
          Business Impact Analysis
        </h2>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Overall Risk</span>
              <ArrowTrendingDownIcon className="h-4 w-4 text-red-500" />
            </div>
            <div className={`text-2xl font-bold ${
              Math.max(
                businessImpactData.overallFinancialScore,
                businessImpactData.overallOperationalScore,
                businessImpactData.overallComplianceScore,
                businessImpactData.overallReputationalScore
              ) >= 8 ? 'text-red-600' : 'text-orange-600'
            }`}>
              {Math.max(
                businessImpactData.overallFinancialScore,
                businessImpactData.overallOperationalScore,
                businessImpactData.overallComplianceScore,
                businessImpactData.overallReputationalScore
              ) || 0}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">Highest Impact Score</div>
          </div>

          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Total Impacts</span>
              <BriefcaseIcon className="h-4 w-4 text-blue-500" />
            </div>
            <div className="text-2xl font-bold text-gray-900 dark:text-white">
              {businessImpactData.financialImpacts.length + 
               businessImpactData.operationalImpacts.length + 
               businessImpactData.complianceImpacts.length + 
               businessImpactData.reputationalImpacts.length}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">Across all categories</div>
          </div>

          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Critical Risks</span>
              <ExclamationTriangleIcon className="h-4 w-4 text-red-500" />
            </div>
            <div className="text-2xl font-bold text-red-600">
              {businessImpactData.financialImpacts.filter(i => i.severity === 'critical' || i.severity === 'very_high').length +
               businessImpactData.operationalImpacts.filter(i => i.severity === 'critical' || i.severity === 'very_high').length +
               businessImpactData.complianceImpacts.filter(i => i.severity === 'critical' || i.severity === 'very_high').length +
               businessImpactData.reputationalImpacts.filter(i => i.severity === 'critical' || i.severity === 'very_high').length}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">Require immediate attention</div>
          </div>

          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Affected Areas</span>
              <ScaleIcon className="h-4 w-4 text-purple-500" />
            </div>
            <div className="text-2xl font-bold text-gray-900 dark:text-white">
              {[businessImpactData.financialImpacts.length > 0, 
                businessImpactData.operationalImpacts.length > 0,
                businessImpactData.complianceImpacts.length > 0,
                businessImpactData.reputationalImpacts.length > 0].filter(Boolean).length}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">Impact categories</div>
          </div>
        </div>
      </div>

      {/* Individual Impact Sections */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {renderImpactSection(
          'Financial Impact',
          'financial',
          businessImpactData.financialImpacts,
          <CurrencyDollarIcon className="h-5 w-5 text-green-500" />,
          businessImpactData.overallFinancialScore
        )}

        {renderImpactSection(
          'Operational Impact',
          'operational',
          businessImpactData.operationalImpacts,
          <BuildingOfficeIcon className="h-5 w-5 text-blue-500" />,
          businessImpactData.overallOperationalScore
        )}

        {renderImpactSection(
          'Compliance Impact',
          'compliance',
          businessImpactData.complianceImpacts,
          <ScaleIcon className="h-5 w-5 text-purple-500" />,
          businessImpactData.overallComplianceScore
        )}

        {renderImpactSection(
          'Reputational Impact',
          'reputational',
          businessImpactData.reputationalImpacts,
          <ExclamationTriangleIcon className="h-5 w-5 text-red-500" />,
          businessImpactData.overallReputationalScore
        )}
      </div>
    </div>
  )
}
