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
  ClockIcon
} from '@heroicons/react/24/outline'

interface ComplianceGapPanelProps {
  analysis: any
  darkMode?: boolean
}

export default function ComplianceGapPanel({ analysis, darkMode = false }: ComplianceGapPanelProps) {
  const [expandedGaps, setExpandedGaps] = useState<Set<string>>(new Set())

  const toggleGap = (gapId: string) => {
    const newExpanded = new Set(expandedGaps)
    if (newExpanded.has(gapId)) {
      newExpanded.delete(gapId)
    } else {
      newExpanded.add(gapId)
    }
    setExpandedGaps(newExpanded)
  }

  const getComplianceStatusColor = (status: string) => {
    switch (status) {
      case 'compliant': return 'bg-green-100 text-green-800 border-green-200'
      case 'partial': return 'bg-yellow-100 text-yellow-800 border-yellow-200'
      case 'non-compliant': return 'bg-red-100 text-red-800 border-red-200'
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

  // Extract compliance gaps from analysis
  const extractComplianceData = () => {
    const complianceGaps = analysis?.compliance_gaps || []
    
    // Group by framework
    const nistGaps = complianceGaps.filter((gap: any) => gap.function || gap.category?.includes('NIST'))
    const cisGaps = complianceGaps.filter((gap: any) => gap.control_id || gap.category?.includes('CIS'))
    
    // Calculate compliance scores
    const totalGaps = complianceGaps.length
    const compliantCount = complianceGaps.filter((gap: any) => gap.compliance_status === 'compliant').length
    const partialCount = complianceGaps.filter((gap: any) => gap.compliance_status === 'partial').length
    const nonCompliantCount = complianceGaps.filter((gap: any) => gap.compliance_status === 'non-compliant').length
    
    const complianceScore = totalGaps > 0 ? Math.round((compliantCount / totalGaps) * 100) : 100

    return {
      nistGaps,
      cisGaps,
      totalGaps,
      compliantCount,
      partialCount,
      nonCompliantCount,
      complianceScore
    }
  }

  const complianceData = extractComplianceData()

  const renderGapCard = (gap: any, index: number) => {
    const isExpanded = expandedGaps.has(gap.id || `gap-${index}`)
    const statusIcon = gap.compliance_status === 'compliant' ? 
      <CheckCircleIcon className="h-4 w-4 text-green-500" /> :
      gap.compliance_status === 'partial' ?
      <ExclamationTriangleIcon className="h-4 w-4 text-yellow-500" /> :
      <XCircleIcon className="h-4 w-4 text-red-500" />

    return (
      <div key={gap.id || `gap-${index}`} className={`border rounded-lg ${darkMode ? 'bg-zinc-800 border-zinc-700' : 'bg-white border-gray-200'}`}>
        <div 
          className="p-4 cursor-pointer hover:bg-gray-50 dark:hover:bg-zinc-700 transition-colors"
          onClick={() => toggleGap(gap.id || `gap-${index}`)}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              {isExpanded ? 
                <ChevronDownIcon className="h-5 w-5 text-gray-500" /> : 
                <ChevronRightIcon className="h-5 w-5 text-gray-500" />
              }
              {statusIcon}
              <div>
                <h4 className="font-medium text-gray-900 dark:text-white">
                  {gap.title || gap.category || `Compliance Gap ${index + 1}`}
                </h4>
                <div className="flex items-center space-x-2 mt-1">
                  {gap.function && (
                    <span className="text-xs text-blue-600 dark:text-blue-400">
                      NIST: {gap.function}
                    </span>
                  )}
                  {gap.control_id && (
                    <span className="text-xs text-green-600 dark:text-green-400">
                      CIS: {gap.control_id}
                    </span>
                  )}
                </div>
              </div>
            </div>
            <div className="flex items-center space-x-2">
              <span className={`px-2 py-1 text-xs font-medium rounded border ${getComplianceStatusColor(gap.compliance_status)}`}>
                {gap.compliance_status?.toUpperCase() || 'UNKNOWN'}
              </span>
              {gap.implementation_effort && (
                <span className={`px-2 py-1 text-xs font-medium rounded ${getEffortColor(gap.implementation_effort)}`}>
                  {gap.implementation_effort.toUpperCase()} EFFORT
                </span>
              )}
            </div>
          </div>
        </div>

        {isExpanded && (
          <div className="border-t border-gray-200 dark:border-zinc-700 p-4">
            <div className="space-y-4">
              {gap.description && (
                <div>
                  <h5 className="text-sm font-medium text-gray-900 dark:text-white mb-2">Description</h5>
                  <p className="text-sm text-gray-600 dark:text-gray-300">
                    {gap.description}
                  </p>
                </div>
              )}

              {gap.recommendation && (
                <div>
                  <h5 className="text-sm font-medium text-gray-900 dark:text-white mb-2">Recommendation</h5>
                  <p className="text-sm text-gray-600 dark:text-gray-300">
                    {gap.recommendation}
                  </p>
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <h5 className="text-sm font-medium text-gray-900 dark:text-white mb-2">Compliance Details</h5>
                  <div className="space-y-1 text-sm text-gray-600 dark:text-gray-300">
                    {gap.function && <div><strong>Function:</strong> {gap.function}</div>}
                    {gap.category && <div><strong>Category:</strong> {gap.category}</div>}
                    {gap.control_id && <div><strong>Control ID:</strong> {gap.control_id}</div>}
                    {gap.compliance_status && <div><strong>Status:</strong> {gap.compliance_status}</div>}
                  </div>
                </div>

                <div>
                  <h5 className="text-sm font-medium text-gray-900 dark:text-white mb-2">Implementation</h5>
                  <div className="space-y-1 text-sm text-gray-600 dark:text-gray-300">
                    {gap.implementation_effort && <div><strong>Effort:</strong> {gap.implementation_effort}</div>}
                    {gap.priority && <div><strong>Priority:</strong> {gap.priority}</div>}
                    {gap.estimated_cost && <div><strong>Cost:</strong> {gap.estimated_cost}</div>}
                    {gap.timeline && <div><strong>Timeline:</strong> {gap.timeline}</div>}
                  </div>
                </div>
              </div>

              {gap.evidence && (
                <div>
                  <h5 className="text-sm font-medium text-gray-900 dark:text-white mb-2">Evidence</h5>
                  <p className="text-sm text-gray-600 dark:text-gray-300 italic">
                    {gap.evidence}
                  </p>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    )
  }

  return (
    <div className={`rounded-lg border p-6 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-gray-200'}`}>
      <h2 className={`text-xl font-bold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
        <ShieldCheckIcon className="h-6 w-6 text-blue-500" />
        Compliance Gap Analysis
      </h2>

      {/* Compliance Score Overview */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
        <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Overall Compliance</span>
            <ShieldCheckIcon className="h-4 w-4 text-blue-500" />
          </div>
          <div className={`text-2xl font-bold ${
            complianceData.complianceScore >= 80 ? 'text-green-600' :
            complianceData.complianceScore >= 60 ? 'text-yellow-600' :
            'text-red-600'
          }`}>
            {complianceData.complianceScore}%
          </div>
          <div className="text-xs text-gray-500 dark:text-gray-400">
            {complianceData.totalGaps} gaps identified
          </div>
        </div>

        <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
          <div className="flex items-center gap-2 mb-2">
            <CheckCircleIcon className="h-4 w-4 text-green-500" />
            <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Compliant</span>
          </div>
          <div className="text-2xl font-bold text-green-600">
            {complianceData.compliantCount}
          </div>
          <div className="text-xs text-gray-500 dark:text-gray-400">
            {complianceData.totalGaps > 0 ? Math.round((complianceData.compliantCount / complianceData.totalGaps) * 100) : 100}% of total
          </div>
        </div>

        <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
          <div className="flex items-center gap-2 mb-2">
            <ExclamationTriangleIcon className="h-4 w-4 text-yellow-500" />
            <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Partial</span>
          </div>
          <div className="text-2xl font-bold text-yellow-600">
            {complianceData.partialCount}
          </div>
          <div className="text-xs text-gray-500 dark:text-gray-400">
            {complianceData.totalGaps > 0 ? Math.round((complianceData.partialCount / complianceData.totalGaps) * 100) : 0}% of total
          </div>
        </div>

        <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
          <div className="flex items-center gap-2 mb-2">
            <XCircleIcon className="h-4 w-4 text-red-500" />
            <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Non-Compliant</span>
          </div>
          <div className="text-2xl font-bold text-red-600">
            {complianceData.nonCompliantCount}
          </div>
          <div className="text-xs text-gray-500 dark:text-gray-400">
            {complianceData.totalGaps > 0 ? Math.round((complianceData.nonCompliantCount / complianceData.totalGaps) * 100) : 0}% of total
          </div>
        </div>
      </div>

      {/* Framework Breakdown */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
        <div>
          <h3 className={`text-lg font-semibold mb-3 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            <InformationCircleIcon className="h-5 w-5 text-blue-500" />
            NIST Cybersecurity Framework
          </h3>
          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm text-gray-600 dark:text-gray-400">Gaps Identified</span>
              <span className="text-lg font-bold text-blue-600">{complianceData.nistGaps.length}</span>
            </div>
            {complianceData.nistGaps.length > 0 && (
              <div className="space-y-1">
                {complianceData.nistGaps.slice(0, 3).map((gap: any, index: number) => (
                  <div key={index} className="text-xs text-gray-600 dark:text-gray-300">
                    • {gap.title || gap.category}
                  </div>
                ))}
                {complianceData.nistGaps.length > 3 && (
                  <div className="text-xs text-gray-500 dark:text-gray-400">
                    ... and {complianceData.nistGaps.length - 3} more
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        <div>
          <h3 className={`text-lg font-semibold mb-3 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            <ClockIcon className="h-5 w-5 text-green-500" />
            CIS Controls
          </h3>
          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm text-gray-600 dark:text-gray-400">Controls Assessed</span>
              <span className="text-lg font-bold text-green-600">{complianceData.cisGaps.length}</span>
            </div>
            {complianceData.cisGaps.length > 0 && (
              <div className="space-y-1">
                {complianceData.cisGaps.slice(0, 3).map((gap: any, index: number) => (
                  <div key={index} className="text-xs text-gray-600 dark:text-gray-300">
                    • {gap.title || `Control ${gap.control_id}`}
                  </div>
                ))}
                {complianceData.cisGaps.length > 3 && (
                  <div className="text-xs text-gray-500 dark:text-gray-400">
                    ... and {complianceData.cisGaps.length - 3} more
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Detailed Gaps List */}
      <div>
        <h3 className={`text-lg font-semibold mb-3 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
          Detailed Compliance Gaps
        </h3>
        <div className="space-y-3">
          {[...complianceData.nistGaps, ...complianceData.cisGaps].map((gap: any, index: number) => 
            renderGapCard(gap, index)
          )}
        </div>
      </div>

      {complianceData.totalGaps === 0 && (
        <div className={`text-center py-8 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
          <CheckCircleIcon className="h-12 w-12 mx-auto mb-4 text-green-500" />
          <p className="text-lg font-medium">No Compliance Gaps Detected</p>
          <p className="text-sm mt-2">Your system appears to be compliant with assessed frameworks.</p>
        </div>
      )}
    </div>
  )
}
