'use client'

import { useState, useEffect } from 'react'
import { 
  ChartBarIcon, 
  ArrowTrendingUpIcon, 
  ShieldCheckIcon,
  ExclamationTriangleIcon,
  CalendarIcon
} from '@heroicons/react/24/outline'

interface MetricData {
  total_analyses: number
  analyses_this_month: number
  avg_confidence_score: number
  critical_findings: number
  high_findings: number
  medium_findings: number
  low_findings: number
  trends: {
    monthly_analyses: Array<{ month: string; count: number }>
    finding_severity_trend: Array<{ month: string; critical: number; high: number; medium: number; low: number }>
    confidence_trend: Array<{ month: string; avg_confidence: number }>
  }
  top_threats: Array<{ category: string; count: number; percentage: number }>
  component_risk: Array<{ component: string; risk_score: number; findings_count: number }>
}

export default function MetricsDashboard() {
  const [metrics, setMetrics] = useState<MetricData | null>(null)
  const [loading, setLoading] = useState(true)
  const [timeRange, setTimeRange] = useState<'30d' | '90d' | '1y'>('90d')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    loadMetrics()
  }, [timeRange])

  const loadMetrics = async () => {
    setLoading(true)
    setError(null)
    try {
      if (!process.env.NEXT_PUBLIC_API_URL) {
        throw new Error('NEXT_PUBLIC_API_URL is not set')
      }

      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/analysis/metrics?time_range=${timeRange}`
      )
      
      if (response.ok) {
        const data = await response.json()
        setMetrics(data)
      } else {
        throw new Error(`Failed to load metrics: ${response.status} ${response.statusText}`)
      }
    } catch (error) {
      console.error('Failed to load metrics:', error)
      setMetrics(null)
      setError(error instanceof Error ? error.message : 'Failed to load metrics')
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="max-w-6xl mx-auto">
        <div className="text-center py-12">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600 mx-auto mb-4"></div>
          <p className="text-gray-600">Loading metrics...</p>
        </div>
      </div>
    )
  }

  if (!metrics) {
    return (
      <div className="max-w-6xl mx-auto">
        <div className="text-center py-12">
          <ChartBarIcon className="h-12 w-12 text-gray-400 mx-auto mb-4" />
          <p className="text-gray-600">{error || 'No metrics data available'}</p>
        </div>
      </div>
    )
  }

  return (
    <div className="max-w-6xl mx-auto">
      <div className="mb-8">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-2xl font-bold text-gray-900 mb-2">Security Metrics Dashboard</h2>
            <p className="text-gray-600">
              Track security review trends and identify areas for improvement.
            </p>
          </div>
          <div className="flex items-center space-x-2">
            <CalendarIcon className="h-5 w-5 text-gray-400" />
            <select
              value={timeRange}
              onChange={(e) => setTimeRange(e.target.value as '30d' | '90d' | '1y')}
              className="input text-sm"
            >
              <option value="30d">Last 30 Days</option>
              <option value="90d">Last 90 Days</option>
              <option value="1y">Last Year</option>
            </select>
          </div>
        </div>
      </div>

      {/* Key Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        <div className="card">
          <div className="card-body">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-600">Total Analyses</p>
                <p className="text-2xl font-bold text-gray-900">{metrics.total_analyses}</p>
              </div>
              <ChartBarIcon className="h-8 w-8 text-blue-500" />
            </div>
            <div className="mt-2">
              <span className="text-sm text-green-600">+{metrics.analyses_this_month} this month</span>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-body">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-600">Avg Confidence</p>
                <p className="text-2xl font-bold text-gray-900">
                  {(metrics.avg_confidence_score * 100).toFixed(1)}%
                </p>
              </div>
              <ArrowTrendingUpIcon className="h-8 w-8 text-green-500" />
            </div>
            <div className="mt-2">
              <span className="text-sm text-green-600">Above target</span>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-body">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-600">Critical Findings</p>
                <p className="text-2xl font-bold text-red-600">{metrics.critical_findings}</p>
              </div>
              <ExclamationTriangleIcon className="h-8 w-8 text-red-500" />
            </div>
            <div className="mt-2">
              <span className="text-sm text-red-600">Requires attention</span>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-body">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-600">Total Findings</p>
                <p className="text-2xl font-bold text-gray-900">
                  {metrics.critical_findings + metrics.high_findings + metrics.medium_findings + metrics.low_findings}
                </p>
              </div>
              <ShieldCheckIcon className="h-8 w-8 text-purple-500" />
            </div>
            <div className="mt-2">
              <span className="text-sm text-gray-600">All severities</span>
            </div>
          </div>
        </div>
      </div>

      {/* Charts Section */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 mb-8">
        {/* Analysis Volume Trend */}
        <div className="card">
          <div className="card-body">
            <h3 className="text-lg font-medium text-gray-900 mb-4">Analysis Volume Trend</h3>
            <div className="h-64 flex items-end space-x-2">
              {metrics.trends.monthly_analyses.map((data, index) => (
                <div key={data.month} className="flex-1 flex flex-col items-center">
                  <div className="w-full bg-blue-500 rounded-t" style={{ height: `${(data.count / 35) * 100}%` }}></div>
                  <span className="text-xs text-gray-600 mt-2">{data.month}</span>
                  <span className="text-xs font-medium">{data.count}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Finding Severity Trend */}
        <div className="card">
          <div className="card-body">
            <h3 className="text-lg font-medium text-gray-900 mb-4">Finding Severity Trend</h3>
            <div className="space-y-3">
              {['critical', 'high', 'medium', 'low'].map((severity) => (
                <div key={severity} className="flex items-center">
                  <div className="w-20 text-sm capitalize">{severity}</div>
                  <div className="flex-1 h-6 bg-gray-200 rounded-full overflow-hidden">
                    <div 
                      className={`h-full ${
                        severity === 'critical' ? 'bg-red-500' :
                        severity === 'high' ? 'bg-orange-500' :
                        severity === 'medium' ? 'bg-yellow-500' : 'bg-green-500'
                      }`}
                      style={{ 
                        width: `${(metrics[`${severity}_findings` as keyof MetricData] as number / 150) * 100}%` 
                      }}
                    ></div>
                  </div>
                  <div className="w-12 text-right text-sm font-medium">
                    {metrics[`${severity}_findings` as keyof MetricData] as number}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Detailed Analysis */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Top Threat Categories */}
        <div className="card">
          <div className="card-body">
            <h3 className="text-lg font-medium text-gray-900 mb-4">Top Threat Categories</h3>
            <div className="space-y-3">
              {metrics.top_threats.map((threat, index) => (
                <div key={threat.category} className="flex items-center justify-between">
                  <div className="flex items-center space-x-3">
                    <div className="w-8 h-8 bg-blue-100 rounded-full flex items-center justify-center text-sm font-medium text-blue-600">
                      {index + 1}
                    </div>
                    <span className="text-sm font-medium">{threat.category}</span>
                  </div>
                  <div className="flex items-center space-x-4">
                    <div className="w-24 bg-gray-200 rounded-full h-2">
                      <div 
                        className="bg-blue-500 h-2 rounded-full"
                        style={{ width: `${threat.percentage}%` }}
                      ></div>
                    </div>
                    <span className="text-sm text-gray-600 w-12 text-right">{threat.count}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* High-Risk Components */}
        <div className="card">
          <div className="card-body">
            <h3 className="text-lg font-medium text-gray-900 mb-4">High-Risk Components</h3>
            <div className="space-y-3">
              {metrics.component_risk.map((component) => (
                <div key={component.component} className="flex items-center justify-between">
                  <div>
                    <div className="text-sm font-medium">{component.component}</div>
                    <div className="text-xs text-gray-500">{component.findings_count} findings</div>
                  </div>
                  <div className="flex items-center space-x-2">
                    <div className="w-16 bg-gray-200 rounded-full h-2">
                      <div 
                        className={`h-2 rounded-full ${
                          component.risk_score >= 8 ? 'bg-red-500' :
                          component.risk_score >= 6 ? 'bg-orange-500' :
                          component.risk_score >= 4 ? 'bg-yellow-500' : 'bg-green-500'
                        }`}
                        style={{ width: `${(component.risk_score / 10) * 100}%` }}
                      ></div>
                    </div>
                    <span className="text-sm font-medium w-8 text-right">{component.risk_score.toFixed(1)}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
