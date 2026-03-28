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
  SparklesIcon
} from '@heroicons/react/24/outline'

interface PerformanceTransparencyPanelProps {
  analysis: any
  darkMode?: boolean
}

export default function PerformanceTransparencyPanel({ analysis, darkMode = false }: PerformanceTransparencyPanelProps) {
  const [expandedMetrics, setExpandedMetrics] = useState<Set<string>>(new Set(['overview']))

  const toggleMetric = (metric: string) => {
    const newExpanded = new Set(expandedMetrics)
    if (newExpanded.has(metric)) {
      newExpanded.delete(metric)
    } else {
      newExpanded.add(metric)
    }
    setExpandedMetrics(newExpanded)
  }

  const getPerformanceColor = (value: number, thresholds: { good: number; warning: number }) => {
    if (value <= thresholds.good) return 'text-green-600'
    if (value <= thresholds.warning) return 'text-yellow-600'
    return 'text-red-600'
  }

  const getOptimizationLevelColor = (level: string) => {
    switch (level) {
      case 'maximum': return 'text-green-600 bg-green-50 border-green-200'
      case 'high': return 'text-blue-600 bg-blue-50 border-blue-200'
      case 'medium': return 'text-yellow-600 bg-yellow-50 border-yellow-200'
      case 'low': return 'text-red-600 bg-red-50 border-red-200'
      default: return 'text-gray-600 bg-gray-50 border-gray-200'
    }
  }

  // Extract performance data from analysis
  const extractPerformanceData = () => {
    const analysisMetrics = analysis?.analysis_metrics || {}
    const durationSeconds = analysis?.duration_seconds || 0
    const processingDuration = analysis?.processing_duration_seconds || 0
    const setupDuration = analysis?.setup_duration_seconds || 0
    const components = analysis?.components || []
    
    // Backend optimization metrics
    const llmCallsUsed = analysisMetrics.llm_calls_used || 3
    const optimizationLevel = analysisMetrics.optimization_level || 'unknown'
    const stagesCompleted = analysisMetrics.stages_completed || 0
    const totalFindings = analysisMetrics.total_findings || 0
    const totalThreats = analysisMetrics.total_threats || 0
    const totalComplianceGaps = analysisMetrics.total_compliance_gaps || 0
    const criticalFindings = analysisMetrics.critical_findings || 0
    const highFindings = analysisMetrics.high_findings || 0

    // Calculate efficiency metrics
    const findingsPerSecond = durationSeconds > 0 ? (totalFindings / durationSeconds).toFixed(2) : '0'
    const componentsPerSecond = durationSeconds > 0 ? (components.length / durationSeconds).toFixed(2) : '0'
    const processingEfficiency = durationSeconds > 0 ? ((processingDuration / durationSeconds) * 100).toFixed(1) : '0'
    
    // Estimate costs (rough estimates)
    const llmCallCost = 0.002 // $0.002 per call (rough estimate)
    const estimatedCost = (llmCallsUsed * llmCallCost).toFixed(4)
    
    return {
      duration: {
        total: durationSeconds,
        processing: processingDuration,
        setup: setupDuration,
        average: durationSeconds > 0 ? durationSeconds : 0
      },
      efficiency: {
        findingsPerSecond: parseFloat(findingsPerSecond),
        componentsPerSecond: parseFloat(componentsPerSecond),
        processingEfficiency: parseFloat(processingEfficiency),
        throughput: totalFindings + totalThreats + totalComplianceGaps
      },
      optimization: {
        llmCallsUsed,
        optimizationLevel,
        stagesCompleted,
        maxStages: 3, // Based on optimized analyzer
        optimizationScore: (stagesCompleted / 3) * 100
      },
      costs: {
        estimatedCost: parseFloat(estimatedCost),
        llmCallCost,
        totalCalls: llmCallsUsed,
        costPerFinding: totalFindings > 0 ? (parseFloat(estimatedCost) / totalFindings).toFixed(6) : '0'
      },
      quality: {
        totalFindings,
        criticalFindings,
        highFindings,
        findingsQuality: totalFindings > 0 ? ((criticalFindings + highFindings) / totalFindings * 100).toFixed(1) : '0'
      }
    }
  }

  const performanceData = extractPerformanceData()

  const renderMetricSection = (title: string, icon: React.ReactNode, data: any, sectionKey: string) => {
    const isExpanded = expandedMetrics.has(sectionKey)
    
    return (
      <div className={`border rounded-lg ${darkMode ? 'bg-zinc-800 border-zinc-700' : 'bg-white border-gray-200'}`}>
        <div 
          className="p-4 cursor-pointer hover:bg-gray-50 dark:hover:bg-zinc-700 transition-colors"
          onClick={() => toggleMetric(sectionKey)}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              {isExpanded ? 
                <ChevronDownIcon className="h-5 w-5 text-gray-500" /> : 
                <ChevronRightIcon className="h-5 w-5 text-gray-500" />
              }
              {icon}
              <h3 className="font-semibold text-gray-900 dark:text-white">{title}</h3>
            </div>
          </div>
        </div>

        {isExpanded && (
          <div className="border-t border-gray-200 dark:border-zinc-700 p-4">
            <div className="space-y-4">
              {Object.entries(data).map(([key, value]: [string, any]) => (
                <div key={key} className="flex justify-between items-center">
                  <span className="text-sm text-gray-600 dark:text-gray-300 capitalize">
                    {key.replace(/([A-Z])/g, ' $1').trim()}
                  </span>
                  <span className="text-sm font-medium text-gray-900 dark:text-white">
                    {typeof value === 'number' ? 
                      (value < 1 ? value.toFixed(4) : value.toFixed(2)) : 
                      value
                    }
                    {key.includes('rate') || key.includes('score') || key.includes('efficiency') ? '%' : 
                     key.includes('duration') || key.includes('total') || key.includes('average') ? 's' :
                     key.includes('cost') ? '$' : ''}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    )
  }

  return (
    <div className={`rounded-lg border p-6 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-gray-200'}`}>
      <h2 className={`text-xl font-bold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
        <ChartBarIcon className="h-6 w-6 text-indigo-500" />
        Performance Transparency
      </h2>

      {/* Key Performance Indicators */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Total Duration</span>
            <ClockIcon className="h-4 w-4 text-blue-500" />
          </div>
          <div className={`text-2xl font-bold ${getPerformanceColor(performanceData.duration.total, { good: 30, warning: 60 })}`}>
            {performanceData.duration.total.toFixed(1)}s
          </div>
          <div className="text-xs text-gray-500 dark:text-gray-400">
            Processing time
          </div>
        </div>

        <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-gray-600 dark:text-gray-400">LLM Calls</span>
            <CpuChipIcon className="h-4 w-4 text-purple-500" />
          </div>
          <div className={`text-2xl font-bold ${getPerformanceColor(performanceData.optimization.llmCallsUsed, { good: 3, warning: 5 })}`}>
            {performanceData.optimization.llmCallsUsed}
          </div>
          <div className="text-xs text-gray-500 dark:text-gray-400">
            API calls used
          </div>
        </div>

        <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Optimization</span>
            <BoltIcon className="h-4 w-4 text-yellow-500" />
          </div>
          <div className={`text-2xl font-bold ${getPerformanceColor(100 - performanceData.optimization.optimizationScore, { good: 20, warning: 50 })}`}>
            {performanceData.optimization.optimizationScore.toFixed(0)}%
          </div>
          <div className="text-xs text-gray-500 dark:text-gray-400">
            Efficiency score
          </div>
        </div>

        <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Est. Cost</span>
            <CurrencyDollarIcon className="h-4 w-4 text-green-500" />
          </div>
          <div className="text-2xl font-bold text-green-600">
            ${performanceData.costs.estimatedCost.toFixed(4)}
          </div>
          <div className="text-xs text-gray-500 dark:text-gray-400">
            LLM usage cost
          </div>
        </div>
      </div>

      {/* Optimization Level Badge */}
      <div className="mb-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <SparklesIcon className="h-5 w-5 text-purple-500" />
            <span className="text-sm font-medium text-gray-600 dark:text-gray-400">Optimization Level</span>
          </div>
          <span className={`px-3 py-1 text-sm font-medium rounded border ${getOptimizationLevelColor(performanceData.optimization.optimizationLevel)}`}>
            {performanceData.optimization.optimizationLevel.toUpperCase()}
          </span>
        </div>
        <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
          {performanceData.optimization.stagesCompleted}/{performanceData.optimization.maxStages} stages completed
        </p>
      </div>

      {/* Detailed Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {renderMetricSection(
          'Duration Metrics',
          <ClockIcon className="h-5 w-5 text-blue-500" />,
          performanceData.duration,
          'duration'
        )}

        {renderMetricSection(
          'Efficiency Metrics',
          <ChartBarIcon className="h-5 w-5 text-green-500" />,
          performanceData.efficiency,
          'efficiency'
        )}

        {renderMetricSection(
          'Optimization Metrics',
          <BoltIcon className="h-5 w-5 text-yellow-500" />,
          performanceData.optimization,
          'optimization'
        )}

        {renderMetricSection(
          'Cost Analysis',
          <CurrencyDollarIcon className="h-5 w-5 text-green-500" />,
          performanceData.costs,
          'costs'
        )}
      </div>

      {/* Performance Insights */}
      <div className={`mt-6 p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
        <h3 className={`text-lg font-semibold mb-3 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
          <InformationCircleIcon className="h-5 w-5 text-blue-500" />
          Performance Insights
        </h3>
        <div className="space-y-3">
          <div className="flex items-start space-x-2">
            {performanceData.duration.total <= 30 ? (
              <CheckCircleIcon className="h-4 w-4 text-green-500 mt-0.5" />
            ) : (
              <ExclamationTriangleIcon className="h-4 w-4 text-yellow-500 mt-0.5" />
            )}
            <div>
              <p className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                Analysis completed in {performanceData.duration.total.toFixed(1)}s
                {performanceData.duration.total <= 30 ? ' - Excellent performance!' : ' - Consider optimization for faster results'}
              </p>
            </div>
          </div>

          <div className="flex items-start space-x-2">
            {performanceData.optimization.llmCallsUsed <= 3 ? (
              <CheckCircleIcon className="h-4 w-4 text-green-500 mt-0.5" />
            ) : (
              <ExclamationTriangleIcon className="h-4 w-4 text-yellow-500 mt-0.5" />
            )}
            <div>
              <p className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                Used {performanceData.optimization.llmCallsUsed} LLM calls
                {performanceData.optimization.llmCallsUsed <= 3 ? ' - Optimized for efficiency!' : ' - Multiple calls may impact cost'}
              </p>
            </div>
          </div>

          <div className="flex items-start space-x-2">
            {performanceData.efficiency.findingsPerSecond >= 0.5 ? (
              <CheckCircleIcon className="h-4 w-4 text-green-500 mt-0.5" />
            ) : (
              <ExclamationTriangleIcon className="h-4 w-4 text-yellow-500 mt-0.5" />
            )}
            <div>
              <p className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                Generated {performanceData.efficiency.findingsPerSecond} findings per second
                {performanceData.efficiency.findingsPerSecond >= 0.5 ? ' - High throughput achieved!' : ' - Throughput could be improved'}
              </p>
            </div>
          </div>

          <div className="flex items-start space-x-2">
            <ServerIcon className="h-4 w-4 text-blue-500 mt-0.5" />
            <div>
              <p className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                Processing efficiency: {performanceData.efficiency.processingEfficiency}% of total time was active analysis
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Quality Metrics */}
      <div className={`mt-6 p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-gray-50'}`}>
        <h3 className={`text-lg font-semibold mb-3 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
          <CheckCircleIcon className="h-5 w-5 text-green-500" />
          Analysis Quality
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="text-center">
            <div className="text-2xl font-bold text-gray-900 dark:text-white">
              {performanceData.quality.totalFindings}
            </div>
            <div className="text-sm text-gray-500 dark:text-gray-400">Total Findings</div>
          </div>
          <div className="text-center">
            <div className="text-2xl font-bold text-red-600">
              {performanceData.quality.criticalFindings}
            </div>
            <div className="text-sm text-gray-500 dark:text-gray-400">Critical Issues</div>
          </div>
          <div className="text-center">
            <div className="text-2xl font-bold text-orange-600">
              {performanceData.quality.findingsQuality}%
            </div>
            <div className="text-sm text-gray-500 dark:text-gray-400">High-Priority Findings</div>
          </div>
        </div>
      </div>
    </div>
  )
}
