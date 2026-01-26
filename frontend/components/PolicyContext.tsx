'use client'

import { Finding, Analysis } from '@/types'
import { 
  BookOpenIcon,
  ShieldCheckIcon,
  ExclamationTriangleIcon,
  LinkIcon,
  CheckCircleIcon
} from '@heroicons/react/24/outline'

interface PolicyContextProps {
  finding: Finding | null
  analysis: Analysis
}

export default function PolicyContext({ finding, analysis }: PolicyContextProps) {
  if (!finding) {
    return (
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <div className="text-left text-gray-500">
          <BookOpenIcon className="h-12 w-12 text-gray-300 mx-auto mb-3" />
          <h3 className="font-medium text-gray-900 mb-2">Policy Context</h3>
          <p className="text-sm">Select a finding to view the associated policy and compliance requirements.</p>
        </div>
      </div>
    )
  }

  const relatedFindings = analysis.findings.filter(
    f => f.id !== finding.id && f.source_type === finding.source_type
  )

  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200">
      {/* Header */}
      <div className="px-6 py-4 border-b border-gray-200">
        <div className="flex items-center space-x-2">
          <BookOpenIcon className="h-5 w-5 text-primary-500" />
          <h2 className="text-lg font-medium text-gray-900">Policy Context</h2>
        </div>
      </div>

      <div className="p-6 space-y-6">
        {/* Source Policy */}
        <div>
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-medium text-gray-900">Source Policy</h3>
            <span className={`inline-flex items-center px-2 py-1 rounded text-xs font-medium border ${
              finding.source_type === 'internal_mandatory' 
                ? 'bg-purple-50 text-purple-700 border-purple-200'
                : 'bg-green-50 text-green-700 border-green-200'
            }`}>
              {finding.source_type === 'internal_mandatory' ? 'Internal Mandatory' : 'External Recommended'}
            </span>
          </div>

          {finding.citation_url && (
            <div className="bg-gray-50 rounded-lg p-4 mb-3">
              <div className="flex items-start space-x-3">
                <LinkIcon className="h-5 w-5 text-gray-400 mt-0.5" />
                <div className="flex-1">
                  <a
                    href={finding.citation_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-sm font-medium text-primary-600 hover:text-primary-800 break-all"
                  >
                    {finding.citation_url}
                  </a>
                  <p className="text-xs text-gray-500 mt-1">Click to view full policy document</p>
                </div>
              </div>
            </div>
          )}

          {finding.citation_text && (
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <div className="flex items-start space-x-2">
                <BookOpenIcon className="h-5 w-5 text-blue-500 mt-0.5 flex-shrink-0" />
                <div>
                  <h4 className="font-medium text-blue-900 mb-2">Policy Requirement</h4>
                  <p className="text-sm text-blue-800 italic">"{finding.citation_text}"</p>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Compliance Status */}
        <div>
          <h3 className="font-medium text-gray-900 mb-3">Compliance Status</h3>
          <div className="space-y-2">
            <div className="flex items-center space-x-3">
              <div className={`w-3 h-3 rounded-full ${
                finding.severity === 'critical' || finding.severity === 'high'
                  ? 'bg-red-500'
                  : finding.severity === 'medium'
                  ? 'bg-yellow-500'
                  : 'bg-green-500'
              }`}></div>
              <span className="text-sm text-gray-700">
                {finding.severity === 'critical' || finding.severity === 'high'
                  ? 'Non-Compliant'
                  : finding.severity === 'medium'
                  ? 'Partially Compliant'
                  : 'Compliant'
                }
              </span>
            </div>
            
            <div className="flex items-center space-x-3">
              <ExclamationTriangleIcon className="h-4 w-4 text-gray-400" />
              <span className="text-sm text-gray-600">
                Priority: {finding.priority} ({finding.priority === 'P0' ? 'Immediate Action Required' : finding.priority === 'P1' ? 'Address Soon' : 'Address Later'})
              </span>
            </div>
          </div>
        </div>

        {/* Recommendation */}
        {finding.recommendation && (
          <div>
            <h3 className="font-medium text-gray-900 mb-3">Recommended Action</h3>
            <div className="bg-green-50 border border-green-200 rounded-lg p-4">
              <div className="flex items-start space-x-2">
                <CheckCircleIcon className="h-5 w-5 text-green-500 mt-0.5 flex-shrink-0" />
                <div>
                  <h4 className="font-medium text-green-900 mb-2">Implementation Guidance</h4>
                  <p className="text-sm text-green-800">{finding.recommendation}</p>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Related Policies */}
        {relatedFindings.length > 0 && (
          <div>
            <h3 className="font-medium text-gray-900 mb-3">Related Policy Requirements</h3>
            <div className="space-y-2">
              {relatedFindings.slice(0, 3).map((related) => (
                <div key={related.id} className="bg-gray-50 rounded-lg p-3">
                  <div className="flex items-start space-x-2">
                    <ShieldCheckIcon className="h-4 w-4 text-gray-400 mt-0.5 flex-shrink-0" />
                    <div className="flex-1">
                      <p className="text-sm font-medium text-gray-900">{related.title}</p>
                      <p className="text-xs text-gray-600 mt-1 line-clamp-2">{related.description}</p>
                      <div className="flex items-center space-x-2 mt-2">
                        <span className={`inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium ${
                          related.severity === 'critical' ? 'bg-red-100 text-red-800' :
                          related.severity === 'high' ? 'bg-orange-100 text-orange-800' :
                          related.severity === 'medium' ? 'bg-yellow-100 text-yellow-800' :
                          'bg-blue-100 text-blue-800'
                        }`}>
                          {related.severity}
                        </span>
                        <span className="text-xs text-gray-500">{related.priority}</span>
                      </div>
                    </div>
                  </div>
                </div>
              ))}
              {relatedFindings.length > 3 && (
                <p className="text-xs text-gray-500 text-left">
                  +{relatedFindings.length - 3} more related requirements
                </p>
              )}
            </div>
          </div>
        )}

        {/* Compliance Checklist */}
        <div>
          <h3 className="font-medium text-gray-900 mb-3">Compliance Checklist</h3>
          <div className="space-y-2">
            <div className="flex items-center space-x-3">
              <input
                type="checkbox"
                className="h-4 w-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                defaultChecked={false}
              />
              <label className="text-sm text-gray-700">
                Review and implement the recommended action
              </label>
            </div>
            <div className="flex items-center space-x-3">
              <input
                type="checkbox"
                className="h-4 w-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                defaultChecked={false}
              />
              <label className="text-sm text-gray-700">
                Update design documentation to reflect changes
              </label>
            </div>
            <div className="flex items-center space-x-3">
              <input
                type="checkbox"
                className="h-4 w-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                defaultChecked={false}
              />
              <label className="text-sm text-gray-700">
                Schedule follow-up security review
              </label>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
