'use client'

import React, { useState } from 'react'
import { 
  ServerIcon, 
  ShieldCheckIcon, 
  ArrowPathIcon,
  ExclamationTriangleIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  GlobeAltIcon,
  CircleStackIcon,
  CogIcon,
  LockClosedIcon
} from '@heroicons/react/24/outline'

interface ArchitectureVisualizationProps {
  analysis: any
  darkMode?: boolean
}

export default function ArchitectureVisualization({ analysis, darkMode = false }: ArchitectureVisualizationProps) {
  const [expandedSections, setExpandedSections] = useState<Set<string>>(new Set(['dataflows']))

  const toggleSection = (section: string) => {
    const newExpanded = new Set(expandedSections)
    if (newExpanded.has(section)) {
      newExpanded.delete(section)
    } else {
      newExpanded.add(section)
    }
    setExpandedSections(newExpanded)
  }

  const getSecurityLevelColor = (level: string) => {
    switch (level) {
      case 'public': return 'text-green-600 bg-green-50 border-green-200'
      case 'internal': return 'text-blue-600 bg-blue-50 border-blue-200'
      case 'confidential': return 'text-red-600 bg-red-50 border-red-200'
      case 'restricted': return 'text-purple-600 bg-purple-50 border-purple-200'
      default: return 'text-gray-600 bg-gray-50 border-gray-200'
    }
  }

  const getExposureLevelColor = (level: string) => {
    switch (level) {
      case 'external': return 'text-red-600 bg-red-50'
      case 'internal': return 'text-yellow-600 bg-yellow-50'
      case 'isolated': return 'text-green-600 bg-green-50'
      default: return 'text-gray-600 bg-gray-50'
    }
  }

  // Extract architecture data from analysis
  const extractArchitectureData = () => {
    // Try to get from backend architecture_analysis or generate from components
    const architectureAnalysis = analysis?.architecture_analysis
    const components = analysis?.components || []

    // If we have backend architecture analysis, use it
    if (architectureAnalysis) {
      return {
        dataFlows: architectureAnalysis.data_flows || [],
        trustBoundaries: architectureAnalysis.trust_boundaries || [],
        attackSurfaces: architectureAnalysis.attack_surfaces || [],
        architectureAssessment: architectureAnalysis.architecture_assessment || {}
      }
    }

    // Generate architecture insights from components
    // Initialize arrays with proper typing
    const dataFlows: any[] = []
    const trustBoundaries: any[] = []
    const attackSurfaces: any[] = []

    components.forEach((component: any, index: number) => {
      const compName = component.name || `Component ${index + 1}`
      const compType = component.type || 'unknown'

      // Generate data flows based on component types
      if (compType === 'frontend') {
        dataFlows.push({
          from: compName,
          to: 'API Gateway',
          data_type: 'user_requests',
          security_level: 'public',
          encryption_required: true,
          authentication_required: true
        })
      } else if (compType === 'backend') {
        dataFlows.push({
          from: 'API Gateway',
          to: compName,
          data_type: 'api_requests',
          security_level: 'internal',
          encryption_required: true,
          authentication_required: true
        })
      } else if (compType === 'database') {
        dataFlows.push({
          from: 'Backend Services',
          to: compName,
          data_type: 'application_data',
          security_level: 'confidential',
          encryption_required: true,
          authentication_required: true
        })
      }

      // Generate trust boundaries
      if (['frontend', 'api'].includes(compType)) {
        trustBoundaries.push({
          name: `${compType}_boundary`,
          components: [compName],
          security_controls: ['authentication', 'authorization'],
          gaps: []
        })
      }

      // Generate attack surfaces
      if (['frontend', 'api', 'backend'].includes(compType)) {
        attackSurfaces.push({
          name: `${compName}_surface`,
          components: [compName],
          exposure_level: compType === 'frontend' ? 'external' : 'internal',
          potential_threats: ['injection', 'authentication_bypass', 'data_exfiltration']
        })
      }
    })

    return {
      dataFlows,
      trustBoundaries,
      attackSurfaces,
      architectureAssessment: {
        strengths: [`Identified ${components.length} system components`],
        weaknesses: ['Complex data flows require security controls'],
        recommendations: ['Implement zero-trust architecture', 'Add API security']
      }
    }
  }

  const architectureData = extractArchitectureData()

  const renderDataFlow = (flow: any, index: number) => {
    const getFlowIcon = (componentType: string) => {
      switch (componentType.toLowerCase()) {
        case 'frontend':
        case 'user':
          return <GlobeAltIcon className="h-4 w-4 text-blue-500" />
        case 'backend':
        case 'api gateway':
          return <ServerIcon className="h-4 w-4 text-green-500" />
        case 'database':
          return <CircleStackIcon className="h-4 w-4 text-purple-500" />
        default:
          return <CogIcon className="h-4 w-4 text-gray-500" />
      }
    }

    return (
      <div key={index} className={`p-3 rounded-lg border ${darkMode ? 'bg-zinc-800 border-zinc-700' : 'bg-gray-50 border-gray-200'}`}>
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center space-x-2">
            {getFlowIcon(flow.from)}
            <ArrowPathIcon className="h-4 w-4 text-gray-400" />
            {getFlowIcon(flow.to)}
          </div>
          <span className={`px-2 py-1 text-xs font-medium rounded ${getSecurityLevelColor(flow.security_level)}`}>
            {flow.security_level}
          </span>
        </div>
        
        <div className="text-sm">
          <div className="font-medium text-gray-900 dark:text-white">
            {flow.from} → {flow.to}
          </div>
          <div className="text-gray-600 dark:text-gray-300 mt-1">
            Data Type: {flow.data_type}
          </div>
          <div className="flex items-center space-x-4 mt-2 text-xs">
            {flow.encryption_required && (
              <div className="flex items-center space-x-1">
                <LockClosedIcon className="h-3 w-3 text-green-500" />
                <span>Encrypted</span>
              </div>
            )}
            {flow.authentication_required && (
              <div className="flex items-center space-x-1">
                <ShieldCheckIcon className="h-3 w-3 text-blue-500" />
                <span>Auth Required</span>
              </div>
            )}
          </div>
        </div>
      </div>
    )
  }

  const renderTrustBoundary = (boundary: any, index: number) => {
    return (
      <div key={index} className={`p-3 rounded-lg border ${darkMode ? 'bg-zinc-800 border-zinc-700' : 'bg-gray-50 border-gray-200'}`}>
        <div className="flex items-center justify-between mb-2">
          <h4 className="font-medium text-gray-900 dark:text-white">
            {boundary.name}
          </h4>
          <ShieldCheckIcon className="h-4 w-4 text-blue-500" />
        </div>
        
        <div className="space-y-2">
          <div>
            <div className="text-xs text-gray-500 dark:text-gray-400 mb-1">Components:</div>
            <div className="flex flex-wrap gap-1">
              {boundary.components.map((comp: string, compIndex: number) => (
                <span key={compIndex} className={`px-2 py-1 text-xs rounded ${darkMode ? 'bg-zinc-700 text-zinc-300' : 'bg-white border border-gray-300'}`}>
                  {comp}
                </span>
              ))}
            </div>
          </div>
          
          <div>
            <div className="text-xs text-gray-500 dark:text-gray-400 mb-1">Security Controls:</div>
            <div className="flex flex-wrap gap-1">
              {boundary.security_controls.map((control: string, controlIndex: number) => (
                <span key={controlIndex} className="px-2 py-1 text-xs rounded bg-green-100 text-green-800">
                  {control}
                </span>
              ))}
            </div>
          </div>
          
          {boundary.gaps && boundary.gaps.length > 0 && (
            <div>
              <div className="text-xs text-red-500 dark:text-red-400 mb-1">Security Gaps:</div>
              <div className="space-y-1">
                {boundary.gaps.map((gap: string, gapIndex: number) => (
                  <div key={gapIndex} className="text-xs text-red-600 dark:text-red-300">
                    • {gap}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    )
  }

  const renderAttackSurface = (surface: any, index: number) => {
    return (
      <div key={index} className={`p-3 rounded-lg border ${darkMode ? 'bg-zinc-800 border-zinc-700' : 'bg-gray-50 border-gray-200'}`}>
        <div className="flex items-center justify-between mb-2">
          <h4 className="font-medium text-gray-900 dark:text-white">
            {surface.name}
          </h4>
          <span className={`px-2 py-1 text-xs font-medium rounded ${getExposureLevelColor(surface.exposure_level)}`}>
            {surface.exposure_level}
          </span>
        </div>
        
        <div className="space-y-2">
          <div>
            <div className="text-xs text-gray-500 dark:text-gray-400 mb-1">Components:</div>
            <div className="flex flex-wrap gap-1">
              {surface.components.map((comp: string, compIndex: number) => (
                <span key={compIndex} className={`px-2 py-1 text-xs rounded ${darkMode ? 'bg-zinc-700 text-zinc-300' : 'bg-white border border-gray-300'}`}>
                  {comp}
                </span>
              ))}
            </div>
          </div>
          
          <div>
            <div className="text-xs text-gray-500 dark:text-gray-400 mb-1">Potential Threats:</div>
            <div className="flex flex-wrap gap-1">
              {surface.potential_threats.map((threat: string, threatIndex: number) => (
                <span key={threatIndex} className="px-2 py-1 text-xs rounded bg-red-100 text-red-800">
                  {threat}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className={`rounded-lg border p-6 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-gray-200'}`}>
      <h2 className={`text-xl font-bold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
        <ServerIcon className="h-6 w-6 text-indigo-500" />
        Architecture Analysis
      </h2>

      {/* Architecture Overview */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
        <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Data Flows</span>
            <ArrowPathIcon className="h-4 w-4 text-blue-500" />
          </div>
          <div className="text-2xl font-bold text-gray-900 dark:text-white">
            {architectureData.dataFlows.length}
          </div>
          <div className="text-xs text-gray-500 dark:text-gray-400">
            Identified connections
          </div>
        </div>

        <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Trust Boundaries</span>
            <ShieldCheckIcon className="h-4 w-4 text-green-500" />
          </div>
          <div className="text-2xl font-bold text-gray-900 dark:text-white">
            {architectureData.trustBoundaries.length}
          </div>
          <div className="text-xs text-gray-500 dark:text-gray-400">
            Security zones
          </div>
        </div>

        <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Attack Surfaces</span>
            <ExclamationTriangleIcon className="h-4 w-4 text-red-500" />
          </div>
          <div className="text-2xl font-bold text-gray-900 dark:text-white">
            {architectureData.attackSurfaces.length}
          </div>
          <div className="text-xs text-gray-500 dark:text-gray-400">
            Potential entry points
          </div>
        </div>
      </div>

      {/* Data Flows Section */}
      <div className="mb-6">
        <div 
          className="flex items-center justify-between p-3 cursor-pointer hover:bg-gray-50 dark:hover:bg-zinc-800 rounded-lg transition-colors"
          onClick={() => toggleSection('dataflows')}
        >
          <div className="flex items-center space-x-2">
            {expandedSections.has('dataflows') ? 
              <ChevronDownIcon className="h-5 w-5 text-gray-500" /> : 
              <ChevronRightIcon className="h-5 w-5 text-gray-500" />
            }
            <h3 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              Data Flows
            </h3>
          </div>
          <span className={`px-2 py-1 text-xs font-medium rounded ${darkMode ? 'bg-zinc-700 text-zinc-300' : 'bg-gray-100 text-gray-700'}`}>
            {architectureData.dataFlows.length} flows
          </span>
        </div>

        {expandedSections.has('dataflows') && (
          <div className="mt-3 space-y-3">
            {architectureData.dataFlows.map((flow: any, index: number) => renderDataFlow(flow, index))}
          </div>
        )}
      </div>

      {/* Trust Boundaries Section */}
      <div className="mb-6">
        <div 
          className="flex items-center justify-between p-3 cursor-pointer hover:bg-gray-50 dark:hover:bg-zinc-800 rounded-lg transition-colors"
          onClick={() => toggleSection('trustboundaries')}
        >
          <div className="flex items-center space-x-2">
            {expandedSections.has('trustboundaries') ? 
              <ChevronDownIcon className="h-5 w-5 text-gray-500" /> : 
              <ChevronRightIcon className="h-5 w-5 text-gray-500" />
            }
            <h3 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              Trust Boundaries
            </h3>
          </div>
          <span className={`px-2 py-1 text-xs font-medium rounded ${darkMode ? 'bg-zinc-700 text-zinc-300' : 'bg-gray-100 text-gray-700'}`}>
            {architectureData.trustBoundaries.length} boundaries
          </span>
        </div>

        {expandedSections.has('trustboundaries') && (
          <div className="mt-3 grid grid-cols-1 md:grid-cols-2 gap-3">
            {architectureData.trustBoundaries.map((boundary: any, index: number) => renderTrustBoundary(boundary, index))}
          </div>
        )}
      </div>

      {/* Attack Surfaces Section */}
      <div className="mb-6">
        <div 
          className="flex items-center justify-between p-3 cursor-pointer hover:bg-gray-50 dark:hover:bg-zinc-800 rounded-lg transition-colors"
          onClick={() => toggleSection('attacksurfaces')}
        >
          <div className="flex items-center space-x-2">
            {expandedSections.has('attacksurfaces') ? 
              <ChevronDownIcon className="h-5 w-5 text-gray-500" /> : 
              <ChevronRightIcon className="h-5 w-5 text-gray-500" />
            }
            <h3 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              Attack Surfaces
            </h3>
          </div>
          <span className={`px-2 py-1 text-xs font-medium rounded ${darkMode ? 'bg-zinc-700 text-zinc-300' : 'bg-gray-100 text-gray-700'}`}>
            {architectureData.attackSurfaces.length} surfaces
          </span>
        </div>

        {expandedSections.has('attacksurfaces') && (
          <div className="mt-3 grid grid-cols-1 md:grid-cols-2 gap-3">
            {architectureData.attackSurfaces.map((surface: any, index: number) => renderAttackSurface(surface, index))}
          </div>
        )}
      </div>

      {/* Architecture Assessment */}
      <div>
        <h3 className={`text-lg font-semibold mb-3 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
          Architecture Assessment
        </h3>
        <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <h4 className="text-sm font-medium text-green-600 mb-2">Strengths</h4>
              <ul className="space-y-1">
                {architectureData.architectureAssessment.strengths?.map((strength: string, index: number) => (
                  <li key={index} className="text-sm text-gray-600 dark:text-gray-300">
                    • {strength}
                  </li>
                ))}
              </ul>
            </div>
            
            <div>
              <h4 className="text-sm font-medium text-yellow-600 mb-2">Areas for Improvement</h4>
              <ul className="space-y-1">
                {architectureData.architectureAssessment.weaknesses?.map((weakness: string, index: number) => (
                  <li key={index} className="text-sm text-gray-600 dark:text-gray-300">
                    • {weakness}
                  </li>
                ))}
              </ul>
            </div>
            
            <div>
              <h4 className="text-sm font-medium text-blue-600 mb-2">Recommendations</h4>
              <ul className="space-y-1">
                {architectureData.architectureAssessment.recommendations?.map((rec: string, index: number) => (
                  <li key={index} className="text-sm text-gray-600 dark:text-gray-300">
                    • {rec}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
