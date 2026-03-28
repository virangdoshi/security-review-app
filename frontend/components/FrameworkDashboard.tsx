'use client'

import React, { useState } from 'react'
import { 
  ShieldCheckIcon, 
  ExclamationTriangleIcon, 
  CheckCircleIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  InformationCircleIcon
} from '@heroicons/react/24/outline'

interface FrameworkDashboardProps {
  analysis: any
  darkMode?: boolean
}

export default function FrameworkDashboard({ analysis, darkMode = false }: FrameworkDashboardProps) {
  const [expandedFrameworks, setExpandedFrameworks] = useState<Set<string>>(new Set())

  const toggleFramework = (framework: string) => {
    const newExpanded = new Set(expandedFrameworks)
    if (newExpanded.has(framework)) {
      newExpanded.delete(framework)
    } else {
      newExpanded.add(framework)
    }
    setExpandedFrameworks(newExpanded)
  }

  const getSeverityColor = (severity: string) => {
    switch (severity) {
      case 'critical': return 'text-red-600 bg-red-50 border-red-200'
      case 'high': return 'text-orange-600 bg-orange-50 border-orange-200'
      case 'medium': return 'text-yellow-600 bg-yellow-50 border-yellow-200'
      case 'low': return 'text-green-600 bg-green-50 border-green-200'
      default: return 'text-gray-600 bg-gray-50 border-gray-200'
    }
  }

  const getFrameworkIcon = (framework: string) => {
    switch (framework) {
      case 'owasp': return <ShieldCheckIcon className="h-5 w-5 text-purple-500" />
      case 'mitre': return <ExclamationTriangleIcon className="h-5 w-5 text-red-500" />
      case 'nist': return <CheckCircleIcon className="h-5 w-5 text-blue-500" />
      case 'cis': return <InformationCircleIcon className="h-5 w-5 text-green-500" />
      default: return <ShieldCheckIcon className="h-5 w-5 text-gray-500" />
    }
  }

  // Extract framework data from analysis
  const extractFrameworkData = () => {
    const findings = analysis?.findings || []
    
    // OWASP 2025 Categories
    const owaspCategories = findings.reduce((acc: any, finding: any) => {
      const categories = finding.owasp_categories || []
      categories.forEach((cat: string) => {
        if (!acc[cat]) {
          acc[cat] = { name: cat, findings: [], critical: 0, high: 0, medium: 0, low: 0 }
        }
        acc[cat].findings.push(finding)
        acc[cat][finding.severity]++
      })
      return acc
    }, {})

    // MITRE ATT&CK Techniques
    const mitreTechniques = findings.reduce((acc: any, finding: any) => {
      const techniques = finding.mitre_techniques || []
      techniques.forEach((tech: string) => {
        if (!acc[tech]) {
          acc[tech] = { name: tech, findings: [], critical: 0, high: 0, medium: 0, low: 0 }
        }
        acc[tech].findings.push(finding)
        acc[tech][finding.severity]++
      })
      return acc
    }, {})

    // NIST CSF Functions (from compliance gaps or metadata)
    const nistFunctions = analysis?.compliance_gaps?.filter((gap: any) => gap.function) || []
    
    // CIS Controls
    const cisControls = analysis?.compliance_gaps?.filter((gap: any) => gap.control_id) || []

    return {
      owasp: Object.values(owaspCategories),
      mitre: Object.values(mitreTechniques),
      nist: nistFunctions,
      cis: cisControls
    }
  }

  const frameworkData = extractFrameworkData()

  const renderFrameworkSection = (framework: string, title: string, data: any[], color: string) => {
    const isExpanded = expandedFrameworks.has(framework)
    const totalFindings = data.reduce((sum, item) => sum + (item.findings?.length || 1), 0)
    const criticalCount = data.reduce((sum, item) => sum + (item.critical || 0), 0)

    return (
      <div className={`border rounded-lg ${darkMode ? 'bg-zinc-800 border-zinc-700' : 'bg-white border-gray-200'}`}>
        <div 
          className="p-4 cursor-pointer hover:bg-gray-50 dark:hover:bg-zinc-700 transition-colors"
          onClick={() => toggleFramework(framework)}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              {isExpanded ? 
                <ChevronDownIcon className="h-5 w-5 text-gray-500" /> : 
                <ChevronRightIcon className="h-5 w-5 text-gray-500" />
              }
              {getFrameworkIcon(framework)}
              <h3 className="font-semibold text-gray-900 dark:text-white">{title}</h3>
              <span className={`px-2 py-1 text-xs font-medium rounded ${color}`}>
                {data.length} categories
              </span>
            </div>
            <div className="flex items-center space-x-4">
              <div className="text-sm text-gray-500 dark:text-gray-400">
                {totalFindings} findings
              </div>
              {criticalCount > 0 && (
                <div className="text-sm font-medium text-red-600">
                  {criticalCount} critical
                </div>
              )}
            </div>
          </div>
        </div>

        {isExpanded && (
          <div className="border-t border-gray-200 dark:border-zinc-700 p-4">
            <div className="space-y-3">
              {data.map((item, index) => (
                <div key={index} className={`p-3 rounded-lg ${darkMode ? 'bg-zinc-700' : 'bg-gray-50'}`}>
                  <div className="flex items-center justify-between mb-2">
                    <h4 className="font-medium text-gray-900 dark:text-white">
                      {item.name || item.title || `Category ${index + 1}`}
                    </h4>
                    <div className="flex space-x-2">
                      {item.critical > 0 && (
                        <span className="px-2 py-1 text-xs font-medium rounded bg-red-100 text-red-800">
                          {item.critical} Critical
                        </span>
                      )}
                      {item.high > 0 && (
                        <span className="px-2 py-1 text-xs font-medium rounded bg-orange-100 text-orange-800">
                          {item.high} High
                        </span>
                      )}
                    </div>
                  </div>
                  
                  {item.findings && item.findings.length > 0 && (
                    <div className="space-y-2">
                      {item.findings.slice(0, 3).map((finding: any, fIndex: number) => (
                        <div key={fIndex} className="text-sm text-gray-600 dark:text-gray-300">
                          • {finding.title}
                        </div>
                      ))}
                      {item.findings.length > 3 && (
                        <div className="text-sm text-gray-500 dark:text-gray-400">
                          ... and {item.findings.length - 3} more
                        </div>
                      )}
                    </div>
                  )}

                  {item.description && (
                    <p className="text-sm text-gray-600 dark:text-gray-300 mt-2">
                      {item.description}
                    </p>
                  )}

                  {item.compliance_status && (
                    <div className="mt-2">
                      <span className={`px-2 py-1 text-xs font-medium rounded ${
                        item.compliance_status === 'compliant' ? 'bg-green-100 text-green-800' :
                        item.compliance_status === 'partial' ? 'bg-yellow-100 text-yellow-800' :
                        'bg-red-100 text-red-800'
                      }`}>
                        {item.compliance_status.toUpperCase()}
                      </span>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className={`rounded-lg border p-6 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-gray-200'}`}>
        <h2 className={`text-xl font-bold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
          <ShieldCheckIcon className="h-6 w-6 text-purple-500" />
          Security Framework Analysis
        </h2>
        
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="flex items-center gap-2 mb-2">
              <ShieldCheckIcon className="h-4 w-4 text-purple-500" />
              <span className="text-sm font-medium text-gray-600 dark:text-gray-400">OWASP 2025</span>
            </div>
            <div className="text-2xl font-bold text-gray-900 dark:text-white">
              {frameworkData.owasp.length}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">Categories</div>
          </div>

          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="flex items-center gap-2 mb-2">
              <ExclamationTriangleIcon className="h-4 w-4 text-red-500" />
              <span className="text-sm font-medium text-gray-600 dark:text-gray-400">MITRE ATT&CK</span>
            </div>
            <div className="text-2xl font-bold text-gray-900 dark:text-white">
              {frameworkData.mitre.length}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">Techniques</div>
          </div>

          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="flex items-center gap-2 mb-2">
              <CheckCircleIcon className="h-4 w-4 text-blue-500" />
              <span className="text-sm font-medium text-gray-600 dark:text-gray-400">NIST CSF</span>
            </div>
            <div className="text-2xl font-bold text-gray-900 dark:text-white">
              {frameworkData.nist.length}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">Gaps</div>
          </div>

          <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
            <div className="flex items-center gap-2 mb-2">
              <InformationCircleIcon className="h-4 w-4 text-green-500" />
              <span className="text-sm font-medium text-gray-600 dark:text-gray-400">CIS Controls</span>
            </div>
            <div className="text-2xl font-bold text-gray-900 dark:text-white">
              {frameworkData.cis.length}
            </div>
            <div className="text-xs text-gray-500 dark:text-gray-400">Controls</div>
          </div>
        </div>

        <div className="space-y-4">
          {frameworkData.owasp.length > 0 && renderFrameworkSection('owasp', 'OWASP Top 10 2025', frameworkData.owasp, 'bg-purple-100 text-purple-800')}
          {frameworkData.mitre.length > 0 && renderFrameworkSection('mitre', 'MITRE ATT&CK Framework', frameworkData.mitre, 'bg-red-100 text-red-800')}
          {frameworkData.nist.length > 0 && renderFrameworkSection('nist', 'NIST Cybersecurity Framework', frameworkData.nist, 'bg-blue-100 text-blue-800')}
          {frameworkData.cis.length > 0 && renderFrameworkSection('cis', 'CIS Controls', frameworkData.cis, 'bg-green-100 text-green-800')}
        </div>
      </div>
    </div>
  )
}
