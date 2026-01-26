'use client'

import { Analysis, Finding } from '@/types'
import { 
  DocumentIcon,
  ServerIcon,
  CircleStackIcon,
  CloudIcon,
  ShieldCheckIcon,
  ExclamationTriangleIcon
} from '@heroicons/react/24/outline'
import TrustBoundaryVisualization from './TrustBoundaryVisualization'

interface DocumentOverviewProps {
  analysis: Analysis
  onFindingSelect: (finding: Finding) => void
}

export default function DocumentOverview({ analysis, onFindingSelect }: DocumentOverviewProps) {
  const getComponentIcon = (type: string) => {
    switch (type.toLowerCase()) {
      case 'database':
      case 'db':
        return <CircleStackIcon className="h-5 w-5" />
      case 'api':
      case 'service':
        return <ServerIcon className="h-5 w-5" />
      case 'cloud':
      case 'external':
        return <CloudIcon className="h-5 w-5" />
      default:
        return <DocumentIcon className="h-5 w-5" />
    }
  }

  const getComponentColor = (type: string) => {
    switch (type.toLowerCase()) {
      case 'database':
      case 'db':
        return 'text-blue-500 bg-blue-50'
      case 'api':
      case 'service':
        return 'text-green-500 bg-green-50'
      case 'cloud':
      case 'external':
        return 'text-purple-500 bg-purple-50'
      default:
        return 'text-gray-500 bg-gray-50'
    }
  }

  const getTrustBoundaryColor = (boundary: string) => {
    switch (boundary?.toLowerCase()) {
      case 'internal':
        return 'bg-green-100 text-green-800 border-green-200'
      case 'dmz':
      case 'perimeter':
        return 'bg-yellow-100 text-yellow-800 border-yellow-200'
      case 'external':
      case 'untrusted':
        return 'bg-red-100 text-red-800 border-red-200'
      default:
        return 'bg-gray-100 text-gray-800 border-gray-200'
    }
  }

  const criticalFindings = analysis.findings.filter(f => f.severity === 'critical')
  const highFindings = analysis.findings.filter(f => f.severity === 'high')

  return (
    <div className="space-y-6">
      {/* Document Summary */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200">
          <h2 className="text-lg font-medium text-gray-900">Document Overview</h2>
        </div>
        <div className="p-6 space-y-4">
          {/* Analysis Summary */}
          <div className="grid grid-cols-2 gap-4">
            <div className="bg-gray-50 rounded-lg p-3 text-left">
              <div className="text-2xl font-bold text-primary-600">{analysis.components.length}</div>
              <div className="text-xs text-gray-500">Components</div>
            </div>
            <div className="bg-gray-50 rounded-lg p-3 text-left">
              <div className="text-2xl font-bold text-primary-600">{analysis.findings.length}</div>
              <div className="text-xs text-gray-500">Findings</div>
            </div>
          </div>

          {/* Confidence Score */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-gray-700">Analysis Confidence</span>
              <span className="text-sm text-gray-500">{(analysis.confidence_score * 100).toFixed(0)}%</span>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-2">
              <div
                className="bg-primary-600 h-2 rounded-full transition-all duration-300"
                style={{ width: `${analysis.confidence_score * 100}%` }}
              ></div>
            </div>
          </div>

          {/* Critical Issues Alert */}
          {(criticalFindings.length > 0 || highFindings.length > 0) && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-4">
              <div className="flex items-start space-x-2">
                <ExclamationTriangleIcon className="h-5 w-5 text-red-500 mt-0.5 flex-shrink-0" />
                <div>
                  <h3 className="font-medium text-red-900 mb-1">Priority Issues</h3>
                  <p className="text-sm text-red-700 mb-2">
                    {criticalFindings.length > 0 && `${criticalFindings.length} critical${highFindings.length > 0 ? ` • ${highFindings.length} high` : ''} issues require immediate attention.`}
                    {criticalFindings.length === 0 && highFindings.length > 0 && `${highFindings.length} high priority issues need attention.`}
                  </p>
                  <button
                    onClick={() => criticalFindings[0] && onFindingSelect(criticalFindings[0])}
                    className="text-sm font-medium text-red-600 hover:text-red-800"
                  >
                    View Critical Issues →
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Components List */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200">
          <h2 className="text-lg font-medium text-gray-900">System Components</h2>
        </div>
        <div className="p-6">
          <div className="space-y-3">
            {analysis.components.map((component, index) => (
              <div key={index} className="flex items-center space-x-3 p-3 bg-gray-50 rounded-lg">
                <div className={`p-2 rounded-lg ${getComponentColor(component.type)}`}>
                  {getComponentIcon(component.type)}
                </div>
                <div className="flex-1">
                  <div className="font-medium text-gray-900 text-sm">{component.name}</div>
                  <div className="text-xs text-gray-500 capitalize">{component.type}</div>
                  {component.description && (
                    <div className="text-xs text-gray-600 mt-1 line-clamp-2">{component.description}</div>
                  )}
                </div>
                {component.trust_boundary && (
                  <span className={`inline-flex items-center px-2 py-1 rounded text-xs font-medium border ${getTrustBoundaryColor(component.trust_boundary)}`}>
                    {component.trust_boundary}
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Trust Boundary Visualization */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200">
          <h2 className="text-lg font-medium text-gray-900">Trust Boundaries</h2>
        </div>
        <div className="p-6">
          <TrustBoundaryVisualization components={analysis.components} />
        </div>
      </div>

      {/* Threat Summary */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200">
          <h2 className="text-lg font-medium text-gray-900">Threat Overview</h2>
        </div>
        <div className="p-6">
          <div className="space-y-3">
            {analysis.threats.slice(0, 3).map((threat, index) => (
              <div key={index} className="border-l-4 border-orange-400 pl-4 py-2">
                <div className="flex items-center justify-between mb-1">
                  <span className="font-medium text-gray-900 text-sm">{threat.category}</span>
                  <div className="flex items-center space-x-2">
                    <span className="text-xs text-gray-500">{threat.likelihood}</span>
                    <span className="text-xs text-gray-500">{threat.impact}</span>
                  </div>
                </div>
                <p className="text-xs text-gray-600 line-clamp-2">{threat.description}</p>
              </div>
            ))}
            {analysis.threats.length > 3 && (
              <p className="text-xs text-gray-500 text-left">
                +{analysis.threats.length - 3} more threats identified
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
