'use client'

import { useState, useEffect } from 'react'
import { useParams, useRouter } from 'next/navigation'
import { Analysis } from '@/types'
import { useDarkMode } from '@/contexts/DarkModeContext'
import { 
  ArrowLeftIcon,
  ShieldCheckIcon,
  ExclamationTriangleIcon,
  ClockIcon,
  CheckCircleIcon,
  MagnifyingGlassIcon,
  FunnelIcon,
  DocumentTextIcon,
  ChartBarIcon,
  CogIcon
} from '@heroicons/react/24/outline'
import { formatToLocalDate } from '@/lib/dateUtils'
import ReportView from '@/components/ReportView'
import EnhancedRawOutputViewer from '@/components/EnhancedRawOutputViewer'
import Header from '@/components/Header'
import SidebarNavigation from '@/components/SidebarNavigation'

export default function SimplifiedReviewPage() {
  const params = useParams()
  const router = useRouter()
  const { darkMode } = useDarkMode()
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedSeverity, setSelectedSeverity] = useState<string>('all')
  const [selectedPriority, setSelectedPriority] = useState<string>('all')
  const [showFilters, setShowFilters] = useState(false)
  const [showRawOutput, setShowRawOutput] = useState(false)
  const [viewMode, setViewMode] = useState<'summary' | 'detailed' | 'raw'>('summary')

  const apiBaseUrl = process.env.NEXT_PUBLIC_API_URL

  useEffect(() => {
    if (params.id) {
      fetchAnalysis(params.id as string)
    }
  }, [params.id])

  const fetchAnalysis = async (analysisId: string) => {
    try {
      setLoading(true)
      setError(null)

      if (!apiBaseUrl) {
        throw new Error('NEXT_PUBLIC_API_URL is not set')
      }

      const response = await fetch(`${apiBaseUrl}/api/analysis/analyze/${analysisId}`)
      if (!response.ok) {
        throw new Error(`Failed to fetch analysis: ${response.statusText}`)
      }

      const data = await response.json()
      
      // Basic data validation
      const sanitizedData = {
        analysis_id: data.analysis_id || '',
        document_id: data.document_id || '',
        document_title: data.document_title || 'Unknown Document',
        timestamp: data.timestamp || new Date().toISOString(),
        components: Array.isArray(data.components) ? data.components : [],
        threats: Array.isArray(data.threats) ? data.threats : [],
        findings: Array.isArray(data.findings) ? data.findings : [],
        detailed_risks: Array.isArray(data.detailed_risks) ? data.detailed_risks : [],
        gap_analysis: data.gap_analysis || { missing_information: [], unclear_requirements: [], security_gaps: [] },
        summary: data.summary || { executive_summary: 'No summary available', key_findings: [], risk_overview: { critical_count: 0, high_count: 0, medium_count: 0, low_count: 0, overall_risk_level: 'low' as const }, compliance_status: { compliant_areas: [], non_compliant_areas: [], overall_status: 'non_compliant' as const } },
        confidence_score: typeof data.confidence_score === 'number' ? data.confidence_score : 0,
        analysis_metadata: data.analysis_metadata || {},
        raw_llm_output: data.raw_llm_output || ''
      }
      
      setAnalysis(sanitizedData)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch analysis')
      console.error('Error fetching analysis:', err)
    } finally {
      setLoading(false)
    }
  }

  const getFilteredFindings = () => {
    if (!analysis) return []
    
    let filtered = [...analysis.findings]
    
    // Apply search filter
    if (searchQuery) {
      filtered = filtered.filter(finding => 
        finding.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
        finding.description.toLowerCase().includes(searchQuery.toLowerCase())
      )
    }
    
    // Apply severity filter
    if (selectedSeverity !== 'all') {
      filtered = filtered.filter(finding => finding.severity === selectedSeverity)
    }
    
    // Apply priority filter
    if (selectedPriority !== 'all') {
      filtered = filtered.filter(finding => finding.priority === selectedPriority)
    }
    
    return filtered
  }

  const getSeverityColor = (severity: string) => {
    switch (severity.toLowerCase()) {
      case 'critical': return darkMode ? 'text-red-400 bg-red-900/20 border-red-700' : 'text-red-700 bg-red-50 border-red-300'
      case 'high': return darkMode ? 'text-orange-400 bg-orange-900/20 border-orange-700' : 'text-orange-700 bg-orange-50 border-orange-300'
      case 'medium': return darkMode ? 'text-yellow-400 bg-yellow-900/20 border-yellow-700' : 'text-yellow-700 bg-yellow-50 border-yellow-300'
      case 'low': return darkMode ? 'text-green-400 bg-green-900/20 border-green-700' : 'text-green-700 bg-green-50 border-green-300'
      default: return darkMode ? 'text-gray-400 bg-gray-800 border-gray-700' : 'text-gray-700 bg-gray-100 border-gray-300'
    }
  }

  const getPriorityColor = (priority: string) => {
    switch (priority) {
      case 'P0': return darkMode ? 'bg-red-900/30 text-red-400 border-red-700' : 'bg-red-50/50 text-red-700 border-red-300'
      case 'P1': return darkMode ? 'bg-orange-900/30 text-orange-400 border-orange-700' : 'bg-orange-50/50 text-orange-700 border-orange-300'
      case 'P2': return darkMode ? 'bg-yellow-900/30 text-yellow-400 border-yellow-700' : 'bg-yellow-50/50 text-yellow-700 border-yellow-300'
      case 'P3': return darkMode ? 'bg-gray-700/30 text-gray-400 border-gray-600' : 'bg-gray-50/50 text-gray-700 border-gray-300'
      default: return darkMode ? 'bg-gray-700/30 text-gray-400 border-gray-600' : 'bg-gray-50/50 text-gray-700 border-gray-300'
    }
  }

  const getRiskLevel = () => {
    if (!analysis || !analysis.findings) return { level: 'LOW', color: 'green', score: 0 }
    
    const criticalCount = analysis.findings.filter(f => f.priority === 'P0').length
    const highCount = analysis.findings.filter(f => f.priority === 'P1').length
    const mediumCount = analysis.findings.filter(f => f.priority === 'P2').length
    const lowCount = analysis.findings.filter(f => f.priority === 'P3').length
    
    const riskScore = Math.min(100, (criticalCount * 25) + (highCount * 15) + (mediumCount * 10) + (lowCount * 5))
    
    if (riskScore > 75) return { level: 'CRITICAL', color: 'red', score: riskScore }
    if (riskScore > 50) return { level: 'HIGH', color: 'orange', score: riskScore }
    if (riskScore > 25) return { level: 'MEDIUM', color: 'yellow', score: riskScore }
    return { level: 'LOW', color: 'green', score: riskScore }
  }

  const filteredFindings = getFilteredFindings()
  const riskLevel = getRiskLevel()

  if (loading) {
    return (
      <div className={`min-h-screen ${darkMode ? 'bg-gray-900 text-white' : 'bg-gray-50 text-gray-900'}`}>
        <div className="flex h-screen overflow-hidden">
          <SidebarNavigation />
          <div className="flex-1 flex flex-col overflow-hidden">
            <Header />
            <div className="flex-1 overflow-y-auto flex items-center justify-center">
              <div className="text-center space-y-4">
                <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-200 border-t-primary-600"></div>
                <p className="text-lg font-medium">Loading Security Review</p>
                <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Preparing your analysis details...</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    )
  }

  if (error || !analysis) {
    return (
      <div className={`min-h-screen ${darkMode ? 'bg-gray-900 text-white' : 'bg-gray-50 text-gray-900'}`}>
        <div className="flex h-screen overflow-hidden">
          <SidebarNavigation />
          <div className="flex-1 flex flex-col overflow-hidden">
            <Header />
            <div className="flex-1 overflow-y-auto">
              <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
                <button
                  onClick={() => router.push('/reviews')}
                  className={`inline-flex items-center px-4 py-2 text-sm font-medium rounded-lg border transition-all duration-200 ${
                    darkMode 
                      ? 'bg-gray-800 border-gray-700 text-gray-300 hover:bg-gray-700' 
                      : 'bg-white border-gray-300 text-gray-700 hover:bg-gray-50'
                  }`}
                >
                  <ArrowLeftIcon className="h-4 w-4 mr-2" />
                  Back to Reviews
                </button>
                <div className={`mt-6 border rounded-xl p-6 ${darkMode ? 'bg-red-900/20 border-red-700/50' : 'bg-red-50 border-red-200'}`}>
                  <div className="flex">
                    <ExclamationTriangleIcon className="h-6 w-6 text-red-500" />
                    <div className="ml-4">
                      <h3 className={`text-lg font-medium ${darkMode ? 'text-red-300' : 'text-red-800'}`}>
                        Unable to Load Review
                      </h3>
                      <p className={`mt-2 text-sm ${darkMode ? 'text-red-400' : 'text-red-700'}`}>
                        {error || 'The security review could not be found or may have been deleted.'}
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className={`min-h-screen ${darkMode ? 'bg-gray-900 text-white' : 'bg-gray-50 text-gray-900'}`}>
      <div className="flex h-screen overflow-hidden">
        <SidebarNavigation />
        <div className="flex-1 flex flex-col overflow-hidden">
          <Header />
          <div className="flex-1 overflow-y-auto">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
              {/* Back and title */}
              <div className="mb-6">
                <button
            onClick={() => router.push('/reviews')}
            className={`inline-flex items-center px-4 py-2 text-sm font-medium rounded-lg border transition-all duration-200 ${
              darkMode 
                ? 'bg-gray-800 border-gray-700 text-gray-300 hover:bg-gray-700' 
                : 'bg-white border-gray-300 text-gray-700 hover:bg-gray-50'
            }`}
          >
            <ArrowLeftIcon className="h-4 w-4 mr-2" />
            Back to Reviews
          </button>
          
          <div className="mt-4 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
            <div>
              <h1 className={`text-3xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                {analysis.document_title}
              </h1>
              <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} flex items-center mt-2`}>
                <ClockIcon className="h-4 w-4 mr-1.5" />
                {formatToLocalDate(analysis.timestamp, { year: 'numeric', month: 'long', day: 'numeric' })}
              </p>
            </div>
            
            <div className={`px-4 py-2 rounded-xl border ${getPriorityColor(analysis.findings[0]?.priority || 'P3')}`}>
              <span className="font-medium">{riskLevel.level} RISK</span>
            </div>
          </div>
        </div>

        {/* Risk Dashboard */}
        <div className={`p-6 rounded-xl border mb-6 ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'}`}>
          <h2 className={`text-xl font-bold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            <ChartBarIcon className="h-6 w-6" />
            Risk Dashboard
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className={`p-4 rounded-lg ${darkMode ? 'bg-gray-700' : 'bg-gray-50'}`}>
              <div className={`text-2xl font-bold ${riskLevel.color === 'red' ? 'text-red-600' : riskLevel.color === 'orange' ? 'text-orange-600' : riskLevel.color === 'yellow' ? 'text-yellow-600' : 'text-green-600'}`}>
                {riskLevel.score}
              </div>
              <div className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Risk Score</div>
            </div>
            <div className={`p-4 rounded-lg ${darkMode ? 'bg-gray-700' : 'bg-gray-50'}`}>
              <div className="text-2xl font-bold text-red-600">
                {analysis.findings.filter(f => f.priority === 'P0').length}
              </div>
              <div className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Critical</div>
            </div>
            <div className={`p-4 rounded-lg ${darkMode ? 'bg-gray-700' : 'bg-gray-50'}`}>
              <div className="text-2xl font-bold text-orange-600">
                {analysis.findings.filter(f => f.priority === 'P1').length}
              </div>
              <div className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>High</div>
            </div>
            <div className={`p-4 rounded-lg ${darkMode ? 'bg-gray-700' : 'bg-gray-50'}`}>
              <div className="text-2xl font-bold text-yellow-600">
                {analysis.findings.filter(f => f.priority === 'P2').length}
              </div>
              <div className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Medium</div>
            </div>
          </div>
          
          {/* Performance Metrics */}
          {analysis.duration_seconds && (
            <div className={`mt-4 pt-4 border-t ${darkMode ? 'border-gray-700' : 'border-gray-200'}`}>
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <div className={`p-3 rounded-lg ${darkMode ? 'bg-gray-800/50' : 'bg-gray-50'}`}>
                  <div className={`text-lg font-bold font-mono ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    {analysis.duration_seconds.toFixed(1)}s
                  </div>
                  <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Total Duration</div>
                </div>
                {analysis.processing_duration_seconds && (
                  <div className={`p-3 rounded-lg ${darkMode ? 'bg-gray-800/50' : 'bg-gray-50'}`}>
                    <div className={`text-lg font-bold font-mono ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                      {analysis.processing_duration_seconds.toFixed(1)}s
                    </div>
                    <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Processing Time</div>
                  </div>
                )}
                <div className={`p-3 rounded-lg ${darkMode ? 'bg-gray-800/50' : 'bg-gray-50'}`}>
                  <div className={`text-lg font-bold font-mono ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    {analysis.components?.length || 0}
                  </div>
                  <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Components</div>
                </div>
                <div className={`p-3 rounded-lg ${darkMode ? 'bg-gray-800/50' : 'bg-gray-50'}`}>
                  <div className={`text-lg font-bold font-mono ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    {(analysis.confidence_score * 100).toFixed(0)}%
                  </div>
                  <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Confidence</div>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Document Summary */}
        {analysis.summary?.document_summary && (
          <div className={`p-6 rounded-xl border mb-6 ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'}`}>
            <h2 className={`text-xl font-bold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              <DocumentTextIcon className="h-6 w-6" />
              Document Summary
            </h2>
            <div className="space-y-4">
              {/* Purpose */}
              {analysis.summary.document_summary.purpose && (
                <div>
                  <h3 className={`text-sm font-semibold mb-2 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                    📋 Purpose
                  </h3>
                  <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} leading-relaxed`}>
                    {analysis.summary.document_summary.purpose}
                  </p>
                </div>
              )}

              {/* Scope */}
              {analysis.summary.document_summary.scope && (
                <div>
                  <h3 className={`text-sm font-semibold mb-2 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                    🎯 Scope
                  </h3>
                  <div className="space-y-2">
                    {analysis.summary.document_summary.scope.in_scope && (
                      <div>
                        <span className={`text-xs font-medium ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>In Scope:</span>
                        <div className="flex flex-wrap gap-2 mt-1">
                          {analysis.summary.document_summary.scope.in_scope.map((item: string, idx: number) => (
                            <span key={idx} className={`text-xs px-2 py-1 rounded ${darkMode ? 'bg-green-900/20 text-green-400 border border-green-700/50' : 'bg-green-50 text-green-700 border border-green-200'}`}>
                              {item}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                    {analysis.summary.document_summary.scope.out_of_scope && (
                      <div>
                        <span className={`text-xs font-medium ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Out of Scope:</span>
                        <div className="flex flex-wrap gap-2 mt-1">
                          {analysis.summary.document_summary.scope.out_of_scope.map((item: string, idx: number) => (
                            <span key={idx} className={`text-xs px-2 py-1 rounded ${darkMode ? 'bg-gray-700 text-gray-300' : 'bg-gray-100 text-gray-700'}`}>
                              {item}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* Key Components */}
              {analysis.summary.document_summary.key_components && analysis.summary.document_summary.key_components.length > 0 && (
                <div>
                  <h3 className={`text-sm font-semibold mb-2 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                    🏗️ Key Components
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2">
                    {analysis.summary.document_summary.key_components.map((component: string, idx: number) => (
                      <div key={idx} className={`p-3 rounded-lg border ${darkMode ? 'bg-gray-700/50 border-gray-600' : 'bg-gray-50 border-gray-200'}`}>
                        <div className={`font-medium text-sm ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                          {component}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Existing Controls */}
              {analysis.summary.document_summary.existing_controls && analysis.summary.document_summary.existing_controls.length > 0 && (
                <div>
                  <h3 className={`text-sm font-semibold mb-2 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                    ✅ Existing Controls
                  </h3>
                  <div className="space-y-1">
                    {analysis.summary.document_summary.existing_controls.map((control: string, idx: number) => (
                      <div key={idx} className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} flex items-start gap-2`}>
                        <span className="text-green-500 mt-1">•</span>
                        {control}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Stakeholders */}
              {analysis.summary.document_summary.stakeholders && analysis.summary.document_summary.stakeholders.length > 0 && (
                <div>
                  <h3 className={`text-sm font-semibold mb-2 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                    👥 Stakeholders
                  </h3>
                  <div className="flex flex-wrap gap-2">
                    {analysis.summary.document_summary.stakeholders.map((stakeholder: string, idx: number) => (
                      <span key={idx} className={`text-xs px-3 py-1.5 rounded-md ${darkMode ? 'bg-blue-500/10 text-blue-400 border border-blue-500/20' : 'bg-blue-50 text-blue-700 border border-blue-200'}`}>
                        {stakeholder}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Key Findings */}
              {analysis.summary.document_summary.key_findings && analysis.summary.document_summary.key_findings.length > 0 && (
                <div>
                  <h3 className={`text-sm font-semibold mb-2 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                    🔍 Key Findings
                  </h3>
                  <div className="space-y-2">
                    {analysis.summary.document_summary.key_findings.map((finding: string, idx: number) => (
                      <div key={idx} className={`p-3 rounded-lg border ${darkMode ? 'bg-yellow-900/20 border-yellow-700/50' : 'bg-yellow-50 border border-yellow-200'}`}>
                        <p className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                          {finding}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Executive Summary */}
        {analysis.summary?.executive_summary && (
          <div className={`p-6 rounded-xl border mb-6 ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'}`}>
            <h2 className={`text-xl font-bold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              <ChartBarIcon className="h-6 w-6" />
              Executive Summary
            </h2>
            <p className={`text-sm leading-relaxed ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
              {analysis.summary.executive_summary}
            </p>
            
            {/* Key Findings */}
            {analysis.summary.key_findings && analysis.summary.key_findings.length > 0 && (
              <div className={`mt-4 pt-4 border-t ${darkMode ? 'border-gray-700' : 'border-gray-200'}`}>
                <h3 className={`text-sm font-semibold mb-2 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>Key Findings:</h3>
                <ul className="space-y-1">
                  {analysis.summary.key_findings.map((finding, idx) => (
                    <li key={idx} className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} flex items-start gap-2`}>
                      <span className="text-primary-500 mt-1">•</span>
                      {finding}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        {/* System Components */}
        {analysis.components && analysis.components.length > 0 && (
          <div className={`p-6 rounded-xl border mb-6 ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'}`}>
            <h2 className={`text-xl font-bold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              <CogIcon className="h-6 w-6" />
              System Components
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {analysis.components.map((component, index) => (
                <div
                  key={index}
                  className={`p-4 rounded-lg border transition-all hover:scale-105 ${
                    darkMode ? 'bg-gray-700/50 border-gray-600 hover:border-gray-500' : 'bg-gray-50 border-gray-200 hover:border-gray-300'
                  }`}
                >
                  <div className={`font-semibold mb-1 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    {component.name}
                  </div>
                  <div className={`text-xs px-2 py-1 rounded inline-block mb-2 ${darkMode ? 'bg-gray-600 text-gray-300' : 'bg-gray-200 text-gray-700'}`}>
                    {component.type}
                  </div>
                  {component.description && (
                    <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                      {component.description}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Threat Model Overview */}
        {analysis.threats && analysis.threats.length > 0 && (
          <div className={`p-6 rounded-xl border mb-6 ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'}`}>
            <h2 className={`text-xl font-bold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              <ShieldCheckIcon className="h-6 w-6" />
              STRIDE Threat Model
              <span className={`text-sm font-normal px-3 py-1 rounded-full ${darkMode ? 'bg-gray-700 text-gray-400' : 'bg-gray-100 text-gray-600'}`}>
                {analysis.threats.length} threats identified
              </span>
            </h2>
            <div className="space-y-3">
              {analysis.threats.slice(0, 5).map((threat, index) => (
                <div
                  key={index}
                  className={`p-4 rounded-lg border ${darkMode ? 'bg-gray-700/50 border-gray-600' : 'bg-gray-50 border-gray-200'}`}
                >
                  <div className="flex items-start justify-between">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-2">
                        <span className={`text-xs px-2 py-1 rounded font-medium ${
                          darkMode ? 'bg-red-900/30 text-red-400' : 'bg-red-50 text-red-700'
                        }`}>
                          {threat.category}
                        </span>
                        {threat.component && (
                          <span className={`text-xs px-2 py-1 rounded ${darkMode ? 'bg-gray-600 text-gray-300' : 'bg-gray-200 text-gray-700'}`}>
                            {threat.component}
                          </span>
                        )}
                      </div>
                      <h3 className={`font-medium mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                        {threat.category} Threat
                      </h3>
                      <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                        {threat.description}
                      </p>
                    </div>
                    <div className="flex flex-col gap-2 ml-4">
                      <span className={`text-xs px-2 py-1 rounded ${
                        darkMode ? 'bg-orange-900/30 text-orange-400' : 'bg-orange-50 text-orange-700'
                      }`}>
                        {threat.likelihood}
                      </span>
                      <span className={`text-xs px-2 py-1 rounded ${
                        darkMode ? 'bg-purple-900/30 text-purple-400' : 'bg-purple-50 text-purple-700'
                      }`}>
                        {threat.impact}
                      </span>
                    </div>
                  </div>
                </div>
              ))}
              {analysis.threats.length > 5 && (
                <div className={`text-center py-2 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                  <span className="text-sm">... and {analysis.threats.length - 5} more threats</span>
                </div>
              )}
            </div>
          </div>
        )}
        {/* View Mode Selector */}
        <div className={`p-4 rounded-xl border mb-6 ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'}`}>
          <div className="flex items-center justify-between mb-4">
            <h2 className={`text-lg font-bold flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              <DocumentTextIcon className="h-5 w-5" />
              Analysis View
            </h2>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setViewMode('summary')}
                className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-all ${
                  viewMode === 'summary'
                    ? darkMode 
                      ? 'bg-blue-600 text-white' 
                      : 'bg-blue-600 text-white'
                    : darkMode 
                      ? 'bg-gray-700 hover:bg-gray-600 text-gray-300' 
                      : 'bg-gray-100 hover:bg-gray-200 text-gray-700'
                }`}
              >
                Summary
              </button>
              <button
                onClick={() => setViewMode('detailed')}
                className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-all ${
                  viewMode === 'detailed'
                    ? darkMode 
                      ? 'bg-blue-600 text-white' 
                      : 'bg-blue-600 text-white'
                    : darkMode 
                      ? 'bg-gray-700 hover:bg-gray-600 text-gray-300' 
                      : 'bg-gray-100 hover:bg-gray-200 text-gray-700'
                }`}
              >
                Detailed Analysis
              </button>
              <button
                onClick={() => setViewMode('raw')}
                className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-all ${
                  viewMode === 'raw'
                    ? darkMode 
                      ? 'bg-blue-600 text-white' 
                      : 'bg-blue-600 text-white'
                    : darkMode 
                      ? 'bg-gray-700 hover:bg-gray-600 text-gray-300' 
                      : 'bg-gray-100 hover:bg-gray-200 text-gray-700'
                }`}
              >
                Enhanced Raw Output
              </button>
            </div>
          </div>
        </div>

        {/* Content based on view mode */}
        {viewMode === 'detailed' && <ReportView analysis={analysis} darkMode={darkMode} />}
        {viewMode === 'raw' && <EnhancedRawOutputViewer analysis={analysis} darkMode={darkMode} />}

        {/* Summary View - Original findings list */}
        {viewMode === 'summary' && (
          <>
            {/* Filters */}
            <div className={`p-4 rounded-xl border mb-6 ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'}`}>
              <div className="flex items-center justify-between mb-4">
                <h2 className={`text-lg font-bold flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  <DocumentTextIcon className="h-5 w-5" />
                  Security Findings ({filteredFindings.length})
                </h2>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setShowFilters(!showFilters)}
                    className={`p-2 rounded-lg ${darkMode ? 'bg-gray-700 hover:bg-gray-600' : 'bg-gray-100 hover:bg-gray-200'}`}
                  >
                    <FunnelIcon className="h-5 w-5" />
                  </button>
                </div>
              </div>

              {showFilters && (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
                  <div>
                    <input
                      type="text"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Search findings..."
                      className={`w-full px-3 py-2 rounded-lg border focus:outline-none focus:ring-2 focus:ring-primary-500 ${
                        darkMode 
                          ? 'bg-gray-700 border-gray-600 text-white placeholder-gray-400' 
                          : 'bg-white border-gray-300 text-gray-900 placeholder-gray-500'
                      }`}
                    />
                  </div>
                  <div>
                    <select
                      value={selectedSeverity}
                      onChange={(e) => setSelectedSeverity(e.target.value)}
                      className={`w-full px-3 py-2 rounded-lg border focus:outline-none focus:ring-2 focus:ring-primary-500 ${
                        darkMode 
                          ? 'bg-gray-700 border-gray-600 text-white' 
                          : 'bg-white border-gray-300 text-gray-900'
                      }`}
                    >
                      <option value="all">All Severities</option>
                      <option value="critical">Critical</option>
                      <option value="high">High</option>
                      <option value="medium">Medium</option>
                      <option value="low">Low</option>
                    </select>
                  </div>
                  <div>
                    <select
                      value={selectedPriority}
                      onChange={(e) => setSelectedPriority(e.target.value)}
                      className={`w-full px-3 py-2 rounded-lg border focus:outline-none focus:ring-2 focus:ring-primary-500 ${
                        darkMode 
                          ? 'bg-gray-700 border-gray-600 text-white' 
                          : 'bg-white border-gray-300 text-gray-900'
                      }`}
                    >
                      <option value="all">All Priorities</option>
                      <option value="P0">P0 - Critical</option>
                      <option value="P1">P1 - High</option>
                      <option value="P2">P2 - Medium</option>
                      <option value="P3">P3 - Low</option>
                    </select>
                  </div>
                </div>
              )}
            </div>

            {/* Findings List */}
            <div className="space-y-4">
              {filteredFindings.map((finding, index) => (
                <div
                  key={finding.id || index}
                  className={`p-6 rounded-xl border ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'}`}
                >
                  <div className="flex items-start justify-between mb-3">
                    <h3 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                      {finding.title}
                    </h3>
                    <div className="flex items-center space-x-2">
                      <span className={`px-2 py-1 rounded text-xs font-medium border ${getSeverityColor(finding.severity)}`}>
                        {finding.severity}
                      </span>
                      <span className={`px-2 py-1 rounded text-xs font-medium border ${getPriorityColor(finding.priority)}`}>
                        {finding.priority}
                      </span>
                    </div>
                  </div>
                  
                  <p className={`${darkMode ? 'text-gray-300' : 'text-gray-700'} mb-3`}>
                    {finding.description}
                  </p>

                  {/* Enhanced Framework Annotations */}
                  {((finding.stride_categories && finding.stride_categories.length > 0) || 
                    (finding.owasp_categories && finding.owasp_categories.length > 0) || 
                    (finding.cwe_ids && finding.cwe_ids.length > 0) || 
                    (finding.mitre_techniques && finding.mitre_techniques.length > 0)) && (
                    <div className={`mb-4 p-4 rounded-lg border ${darkMode ? 'bg-purple-950/20 border-purple-900/50' : 'bg-purple-50 border-purple-200'}`}>
                      <h4 className={`text-sm font-semibold mb-3 flex items-center gap-2 ${darkMode ? 'text-purple-400' : 'text-purple-700'}`}>
                        <span className="text-lg">🛡️</span>
                        Framework Annotations
                      </h4>
                      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                        {finding.stride_categories && finding.stride_categories.length > 0 && (
                          <div className={`p-3 rounded-lg ${darkMode ? 'bg-zinc-800/50' : 'bg-white'}`}>
                            <div className={`text-xs font-semibold mb-2 flex items-center gap-1 ${darkMode ? 'text-zinc-400' : 'text-slate-500'}`}>
                              <span className="text-red-500">🎯</span> STRIDE
                            </div>
                            <div className="space-y-1">
                              {finding.stride_categories.map((cat: string, idx: number) => (
                                <div key={idx} className={`text-xs px-2 py-1 rounded ${darkMode ? 'bg-red-900/30 text-red-400' : 'bg-red-50 text-red-700'}`}>
                                  {cat}
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                        {finding.owasp_categories && finding.owasp_categories.length > 0 && (
                          <div className={`p-3 rounded-lg ${darkMode ? 'bg-zinc-800/50' : 'bg-white'}`}>
                            <div className={`text-xs font-semibold mb-2 flex items-center gap-1 ${darkMode ? 'text-zinc-400' : 'text-slate-500'}`}>
                              <span className="text-purple-500">🔒</span> OWASP 2025
                            </div>
                            <div className="space-y-1">
                              {finding.owasp_categories.map((cat: string, idx: number) => (
                                <div key={idx} className={`text-xs px-2 py-1 rounded ${darkMode ? 'bg-purple-900/30 text-purple-400' : 'bg-purple-50 text-purple-700'}`}>
                                  {cat}
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                        {finding.cwe_ids && finding.cwe_ids.length > 0 && (
                          <div className={`p-3 rounded-lg ${darkMode ? 'bg-zinc-800/50' : 'bg-white'}`}>
                            <div className={`text-xs font-semibold mb-2 flex items-center gap-1 ${darkMode ? 'text-zinc-400' : 'text-slate-500'}`}>
                              <span className="text-orange-500">⚠️</span> CWE
                            </div>
                            <div className="space-y-1">
                              {finding.cwe_ids.map((cwe: string, idx: number) => (
                                <div key={idx} className={`text-xs px-2 py-1 rounded font-mono ${darkMode ? 'bg-orange-900/30 text-orange-400' : 'bg-orange-50 text-orange-700'}`}>
                                  {cwe}
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                        {finding.mitre_techniques && finding.mitre_techniques.length > 0 && (
                          <div className={`p-3 rounded-lg ${darkMode ? 'bg-zinc-800/50' : 'bg-white'}`}>
                            <div className={`text-xs font-semibold mb-2 flex items-center gap-1 ${darkMode ? 'text-zinc-400' : 'text-slate-500'}`}>
                              <span className="text-blue-500">🎭</span> MITRE ATT&CK
                            </div>
                            <div className="space-y-1">
                              {finding.mitre_techniques.map((tech: string, idx: number) => (
                                <div key={idx} className={`text-xs px-2 py-1 rounded font-mono ${darkMode ? 'bg-blue-900/30 text-blue-400' : 'bg-blue-50 text-blue-700'}`}>
                                  {tech}
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {/* Business Context */}
                  {finding.metadata?.business_context && (
                    <div className={`mb-4 p-3 rounded-lg ${darkMode ? 'bg-yellow-950/20 border-yellow-900/50' : 'bg-yellow-50 border-yellow-200'}`}>
                      <h4 className={`text-sm font-semibold mb-2 flex items-center gap-2 ${darkMode ? 'text-yellow-400' : 'text-yellow-700'}`}>
                        <span className="text-lg">💼</span>
                        Business Context
                      </h4>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                        {finding.metadata.business_context.business_unit && (
                          <div>
                            <div className={`text-xs font-semibold mb-1 ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>
                              Business Unit
                            </div>
                            <div className={`text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-700'}`}>
                              {finding.metadata.business_context.business_unit}
                            </div>
                          </div>
                        )}
                        {finding.metadata.business_context.data_classification && (
                          <div>
                            <div className={`text-xs font-semibold mb-1 ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>
                              Data Classification
                            </div>
                            <span className={`px-2 py-1 text-xs rounded ${
                              finding.metadata.business_context.data_classification === 'public' ? 'bg-green-100 text-green-800' :
                              finding.metadata.business_context.data_classification === 'internal' ? 'bg-blue-100 text-blue-800' :
                              finding.metadata.business_context.data_classification === 'confidential' ? 'bg-orange-100 text-orange-800' :
                              'bg-red-100 text-red-800'
                            }`}>
                              {finding.metadata.business_context.data_classification}
                            </span>
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {/* Technical Details */}
                  {finding.metadata?.technical_details && (
                    <div className={`mb-4 p-3 rounded-lg ${darkMode ? 'bg-indigo-950/20 border-indigo-900/50' : 'bg-indigo-50 border-indigo-200'}`}>
                      <h4 className={`text-sm font-semibold mb-2 flex items-center gap-2 ${darkMode ? 'text-indigo-400' : 'text-indigo-700'}`}>
                        <span className="text-lg">⚙️</span>
                        Technical Details
                      </h4>
                      <div className="flex flex-wrap gap-2">
                        {finding.metadata.technical_details.affected_systems?.map((system: string, idx: number) => (
                          <span key={idx} className={`text-xs px-2 py-1 rounded ${darkMode ? 'bg-indigo-900/30 text-indigo-400' : 'bg-indigo-50 text-indigo-700'}`}>
                            {system}
                          </span>
                        ))}
                        {finding.metadata.technical_details.vulnerability_type && (
                          <span className={`text-xs px-2 py-1 rounded ${darkMode ? 'bg-red-900/30 text-red-400' : 'bg-red-50 text-red-700'}`}>
                            {finding.metadata.technical_details.vulnerability_type}
                          </span>
                        )}
                      </div>
                    </div>
                  )}

                  {/* Enhanced Remediation */}
                  {finding.recommendation && (
                    <div className={`p-3 rounded-lg ${darkMode ? 'bg-green-950/20 border-green-900/50' : 'bg-green-50 border-green-200'}`}>
                      <h4 className={`text-sm font-semibold mb-2 flex items-center gap-2 ${darkMode ? 'text-green-400' : 'text-green-700'}`}>
                        <span className="text-lg">🔧</span>
                        Remediation
                      </h4>
                      <p className={`text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-700'}`}>
                        {finding.recommendation}
                      </p>
                      {finding.metadata?.estimated_effort && (
                        <div className="mt-2">
                          <span className={`px-2 py-1 text-xs rounded ${
                            finding.metadata.estimated_effort === 'high' ? 'bg-red-500/20 text-red-500' :
                            finding.metadata.estimated_effort === 'medium' ? 'bg-yellow-500/20 text-yellow-500' :
                            'bg-green-500/20 text-green-500'
                          }`}>
                            {finding.metadata.estimated_effort.toUpperCase()} EFFORT
                          </span>
                        </div>
                      )}
                    </div>
                  )}

                  {/* Affected Features */}
                  {finding.affected_features && finding.affected_features.length > 0 && (
                    <div className={`mb-4 p-3 rounded-lg ${darkMode ? 'bg-blue-950/20 border border-blue-700/50' : 'bg-blue-50 border border-blue-200'}`}>
                      <h4 className={`text-sm font-semibold mb-2 flex items-center gap-2 ${darkMode ? 'text-blue-400' : 'text-blue-700'}`}>
                        📋 Affected Features
                      </h4>
                      <div className="flex flex-wrap gap-2">
                        {finding.affected_features.map((feature: string, idx: number) => (
                          <span key={idx} className={`text-xs px-3 py-1.5 rounded-md ${darkMode ? 'bg-blue-500/10 text-blue-400 border border-blue-500/20' : 'bg-blue-100 text-blue-700 border border-blue-200'}`}>
                            {feature}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Citation */}
                  {finding.citation_url && (
                    <div className={`mt-3 pt-3 border-t ${darkMode ? 'border-gray-700' : 'border-gray-200'}`}>
                      <a
                        href={finding.citation_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className={`text-sm ${darkMode ? 'text-blue-400 hover:text-blue-300' : 'text-blue-600 hover:text-blue-700'} flex items-center gap-1`}
                      >
                        📖 View Source Documentation
                      </a>
                    </div>
                  )}
                </div>
              ))}
            </div>

            {filteredFindings.length === 0 && (
              <div className={`text-center py-12 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                <ShieldCheckIcon className="h-12 w-12 mx-auto mb-4 opacity-50" />
                <p>No findings match your current filters</p>
              </div>
            )}
          </>
        )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
