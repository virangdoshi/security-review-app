'use client'

import { Finding } from '@/types'
import { 
  ExclamationTriangleIcon,
  ShieldCheckIcon,
  InformationCircleIcon,
  ArrowPathIcon
} from '@heroicons/react/24/outline'

interface FindingCardProps {
  finding: Finding
  isSelected: boolean
  onSelect: () => void
}

export default function FindingCard({ finding, isSelected, onSelect }: FindingCardProps) {
  const getSeverityIcon = (severity: string) => {
    switch (severity) {
      case 'critical':
        return <ExclamationTriangleIcon className="h-5 w-5 text-red-500" />
      case 'high':
        return <ExclamationTriangleIcon className="h-5 w-5 text-orange-500" />
      case 'medium':
        return <InformationCircleIcon className="h-5 w-5 text-yellow-500" />
      case 'low':
        return <ShieldCheckIcon className="h-5 w-5 text-blue-500" />
      default:
        return <InformationCircleIcon className="h-5 w-5 text-gray-500" />
    }
  }

  const getSeverityColor = (severity: string) => {
    switch (severity) {
      case 'critical':
        return 'bg-red-100 text-red-800 border-red-200'
      case 'high':
        return 'bg-orange-100 text-orange-800 border-orange-200'
      case 'medium':
        return 'bg-yellow-100 text-yellow-800 border-yellow-200'
      case 'low':
        return 'bg-blue-100 text-blue-800 border-blue-200'
      default:
        return 'bg-gray-100 text-gray-800 border-gray-200'
    }
  }

  const getPriorityColor = (priority: string) => {
    switch (priority) {
      case 'P0':
        return 'bg-red-50 text-red-700 border-red-200'
      case 'P1':
        return 'bg-yellow-50 text-yellow-700 border-yellow-200'
      case 'P2':
        return 'bg-blue-50 text-blue-700 border-blue-200'
      default:
        return 'bg-gray-50 text-gray-700 border-gray-200'
    }
  }

  const getSourceTypeColor = (sourceType: string) => {
    return sourceType === 'internal_mandatory' 
      ? 'bg-purple-50 text-purple-700 border-purple-200'
      : 'bg-green-50 text-green-700 border-green-200'
  }

  return (
    <div
      className={`p-4 cursor-pointer transition-all duration-200 ${
        isSelected 
          ? 'bg-primary-50 border-l-4 border-primary-500' 
          : 'hover:bg-gray-50 border-l-4 border-transparent'
      }`}
      onClick={onSelect}
    >
      {/* Header */}
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center space-x-2 flex-1">
          {getSeverityIcon(finding.severity)}
          <h3 className="font-medium text-gray-900 text-sm leading-tight">
            {finding.title}
          </h3>
        </div>
        
        <div className="flex items-center space-x-2 ml-2">
          {/* Severity Badge */}
          <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${getSeverityColor(finding.severity)}`}>
            {finding.severity.toUpperCase()}
          </span>
          
          {/* Priority Badge */}
          <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${getPriorityColor(finding.priority)}`}>
            {finding.priority}
          </span>
        </div>
      </div>

      {/* Description */}
      <p className="text-sm text-gray-600 mb-3 line-clamp-2">
        {finding.description}
      </p>

      {/* Component Tag */}
      {finding.component && (
        <div className="mb-3">
          <span className="inline-flex items-center px-2 py-1 rounded text-xs font-medium bg-gray-100 text-gray-700">
            Component: {finding.component}
          </span>
        </div>
      )}

      {/* Source Type and Citation */}
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <span className={`inline-flex items-center px-2 py-1 rounded text-xs font-medium border ${getSourceTypeColor(finding.source_type)}`}>
            {finding.source_type === 'internal_mandatory' ? 'Internal Policy' : 'External Standard'}
          </span>
          
          {finding.citation_url && (
            <a
              href={finding.citation_url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs text-primary-600 hover:text-primary-800 flex items-center"
              onClick={(e) => e.stopPropagation()}
            >
              📖 View Source
            </a>
          )}
        </div>

        {/* Feedback Buttons */}
        <div className="flex items-center space-x-1">
          <button
            className="p-1 text-gray-400 hover:text-green-500 transition-colors"
            onClick={(e) => {
              e.stopPropagation()
              // Handle thumbs up feedback
              console.log('Thumbs up for finding:', finding.id)
            }}
            title="Helpful finding"
          >
            👍
          </button>
          <button
            className="p-1 text-gray-400 hover:text-red-500 transition-colors"
            onClick={(e) => {
              e.stopPropagation()
              // Handle thumbs down feedback
              console.log('Thumbs down for finding:', finding.id)
            }}
            title="Not helpful"
          >
            👎
          </button>
        </div>
      </div>

      {/* Recommendation Preview */}
      {finding.recommendation && (
        <div className="mt-3 pt-3 border-t border-gray-100">
          <div className="flex items-start space-x-2">
            <ArrowPathIcon className="h-4 w-4 text-green-500 mt-0.5 flex-shrink-0" />
            <p className="text-xs text-gray-600 line-clamp-2">
              <span className="font-medium text-green-700">Recommended:</span> {finding.recommendation}
            </p>
          </div>
        </div>
      )}

      {/* Citation Text Preview */}
      {finding.citation_text && (
        <div className="mt-2 p-2 bg-gray-50 rounded text-xs text-gray-500 italic line-clamp-2">
          "{finding.citation_text}"
        </div>
      )}
    </div>
  )
}
