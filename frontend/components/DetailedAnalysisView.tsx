'use client'

import { useState } from 'react'
import { Analysis, DetailedRisk } from '@/types'
import { 
  ChevronDownIcon, 
  ChevronRightIcon, 
  ExclamationTriangleIcon,
  ShieldCheckIcon,
  InformationCircleIcon,
  LightBulbIcon,
  BookOpenIcon,
  WrenchScrewdriverIcon
} from '@heroicons/react/24/outline'

interface DetailedAnalysisViewProps {
  analysis: Analysis
}

export default function DetailedAnalysisView({ analysis }: DetailedAnalysisViewProps) {
  const [expandedRisks, setExpandedRisks] = useState<Set<string>>(new Set())
  const [expandedFindings, setExpandedFindings] = useState<Set<string>>(new Set())

  const toggleRisk = (riskId: string) => {
    const newExpanded = new Set(expandedRisks)
    if (newExpanded.has(riskId)) {
      newExpanded.delete(riskId)
    } else {
      newExpanded.add(riskId)
    }
    setExpandedRisks(newExpanded)
  }

  const toggleFinding = (findingId: string) => {
    const newExpanded = new Set(expandedFindings)
    if (newExpanded.has(findingId)) {
      newExpanded.delete(findingId)
    } else {
      newExpanded.add(findingId)
    }
    setExpandedFindings(newExpanded)
  }

  const getRiskLevelColor = (level: string) => {
    switch (level) {
      case 'critical': return 'text-red-600 bg-red-50 border-red-200'
      case 'high': return 'text-orange-600 bg-orange-50 border-orange-200'
      case 'medium': return 'text-yellow-600 bg-yellow-50 border-yellow-200'
      case 'low': return 'text-green-600 bg-green-50 border-green-200'
      default: return 'text-gray-600 bg-gray-50 border-gray-200'
    }
  }

  const getPriorityColor = (priority: string) => {
    switch (priority) {
      case 'P0': return 'bg-red-100 text-red-800'
      case 'P1': return 'bg-orange-100 text-orange-800'
      case 'P2': return 'bg-yellow-100 text-yellow-800'
      case 'P3': return 'bg-blue-100 text-blue-800'
      default: return 'bg-gray-100 text-gray-800'
    }
  }

  const getEffortColor = (effort: string) => {
    switch (effort) {
      case 'high': return 'text-red-600'
      case 'medium': return 'text-yellow-600'
      case 'low': return 'text-green-600'
      default: return 'text-gray-600'
    }
  }

  return (
    <div className="max-w-6xl mx-auto space-y-8">
      {/* Executive Summary */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <h2 className="text-xl font-semibold text-gray-900 mb-4 flex items-center">
          <InformationCircleIcon className="h-6 w-6 mr-2 text-blue-500" />
          Executive Summary
        </h2>
        <p className="text-gray-700 mb-4">{analysis.summary.executive_summary}</p>
        
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
          <div className="bg-gray-50 rounded-lg p-4">
            <h3 className="font-medium text-gray-900 mb-2">Risk Overview</h3>
            <div className="space-y-1 text-sm">
              <div className="flex justify-between">
                <span className="text-red-600">Critical:</span>
                <span className="font-medium">{analysis.summary.risk_overview.critical_count}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-orange-600">High:</span>
                <span className="font-medium">{analysis.summary.risk_overview.high_count}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-yellow-600">Medium:</span>
                <span className="font-medium">{analysis.summary.risk_overview.medium_count}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-green-600">Low:</span>
                <span className="font-medium">{analysis.summary.risk_overview.low_count}</span>
              </div>
            </div>
            <div className="mt-2 pt-2 border-t border-gray-200">
              <div className="flex justify-between items-center">
                <span className="text-sm font-medium">Overall Risk:</span>
                <span className={`text-sm font-bold px-2 py-1 rounded ${getRiskLevelColor(analysis.summary.risk_overview.overall_risk_level)}`}>
                  {analysis.summary.risk_overview.overall_risk_level.toUpperCase()}
                </span>
              </div>
            </div>
          </div>

          <div className="bg-gray-50 rounded-lg p-4">
            <h3 className="font-medium text-gray-900 mb-2">Compliance Status</h3>
            <div className="space-y-2 text-sm">
              <div>
                <span className="text-green-600">✓ Compliant Areas:</span>
                <ul className="ml-4 mt-1">
                  {analysis.summary.compliance_status.compliant_areas.map((area, idx) => (
                    <li key={idx} className="text-gray-600">• {area}</li>
                  ))}
                </ul>
              </div>
              <div>
                <span className="text-red-600">✗ Non-Compliant Areas:</span>
                <ul className="ml-4 mt-1">
                  {analysis.summary.compliance_status.non_compliant_areas.map((area, idx) => (
                    <li key={idx} className="text-gray-600">• {area}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>

          <div className="bg-gray-50 rounded-lg p-4">
            <h3 className="font-medium text-gray-900 mb-2">Analysis Metadata</h3>
            <div className="space-y-1 text-sm text-gray-600">
              <div><strong>Version:</strong> {analysis.analysis_metadata.analysis_version}</div>
              <div><strong>Duration:</strong> {analysis.analysis_metadata.analysis_duration}s</div>
              <div><strong>Confidence:</strong> {analysis.analysis_metadata.reviewer_confidence}</div>
              <div><strong>Frameworks:</strong></div>
              <ul className="ml-4">
                {analysis.analysis_metadata.frameworks_used.map((fw, idx) => (
                  <li key={idx}>• {fw}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>

        <div>
          <h3 className="font-medium text-gray-900 mb-2">Key Findings</h3>
          <ul className="list-disc list-inside space-y-1 text-sm text-gray-700">
            {analysis.summary.key_findings.map((finding, idx) => (
              <li key={idx}>{finding}</li>
            ))}
          </ul>
        </div>
      </div>

      {/* Detailed Risks */}
      {analysis.detailed_risks && analysis.detailed_risks.length > 0 && (
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
          <h2 className="text-xl font-semibold text-gray-900 mb-4 flex items-center">
            <ExclamationTriangleIcon className="h-6 w-6 mr-2 text-red-500" />
            Detailed Risk Analysis
          </h2>
          
          <div className="space-y-4">
            {analysis.detailed_risks.map((risk) => (
              <div key={risk.risk_id} className="border border-gray-200 rounded-lg">
                <div 
                  className="p-4 cursor-pointer hover:bg-gray-50 transition-colors"
                  onClick={() => toggleRisk(risk.risk_id)}
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-3">
                      {expandedRisks.has(risk.risk_id) ? 
                        <ChevronDownIcon className="h-5 w-5 text-gray-500" /> : 
                        <ChevronRightIcon className="h-5 w-5 text-gray-500" />
                      }
                      <h3 className="font-medium text-gray-900">{risk.title}</h3>
                      <span className={`px-2 py-1 text-xs font-medium rounded ${getRiskLevelColor(risk.impact)}`}>
                        {risk.impact.toUpperCase()}
                      </span>
                      <span className={`px-2 py-1 text-xs font-medium rounded ${getPriorityColor(risk.remediation_plan.priority)}`}>
                        {risk.remediation_plan.priority}
                      </span>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-medium text-gray-900">Risk Score: {risk.risk_score}</div>
                      <div className="text-xs text-gray-500">{risk.likelihood} likelihood</div>
                    </div>
                  </div>
                  <p className="mt-2 text-sm text-gray-600 ml-8">{risk.description}</p>
                </div>

                {expandedRisks.has(risk.risk_id) && (
                  <div className="border-t border-gray-200 p-4 bg-gray-50">
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                      {/* Vulnerability Details */}
                      <div>
                        <h4 className="font-medium text-gray-900 mb-2 flex items-center">
                          <ShieldCheckIcon className="h-4 w-4 mr-2 text-blue-500" />
                          Vulnerability Details
                        </h4>
                        <div className="space-y-2 text-sm">
                          {risk.vulnerability_details.weakness_type && (
                            <div><strong>Weakness Type:</strong> {risk.vulnerability_details.weakness_type}</div>
                          )}
                          {risk.vulnerability_details.cwe_id && (
                            <div><strong>CWE ID:</strong> {risk.vulnerability_details.cwe_id}</div>
                          )}
                          {risk.vulnerability_details.cvss_score && (
                            <div><strong>CVSS Score:</strong> {risk.vulnerability_details.cvss_score}</div>
                          )}
                          {risk.vulnerability_details.attack_vector && (
                            <div><strong>Attack Vector:</strong> {risk.vulnerability_details.attack_vector}</div>
                          )}
                          {risk.vulnerability_details.complexity && (
                            <div><strong>Complexity:</strong> {risk.vulnerability_details.complexity}</div>
                          )}
                          <div><strong>Affected Components:</strong></div>
                          <ul className="ml-4">
                            {risk.affected_components.map((comp, idx) => (
                              <li key={idx}>• {comp}</li>
                            ))}
                          </ul>
                        </div>
                      </div>

                      {/* Business Impact */}
                      <div>
                        <h4 className="font-medium text-gray-900 mb-2">Business Impact</h4>
                        <div className="space-y-2 text-sm">
                          {risk.business_impact.financial_risk && (
                            <div><strong>Financial:</strong> {risk.business_impact.financial_risk}</div>
                          )}
                          {risk.business_impact.operational_risk && (
                            <div><strong>Operational:</strong> {risk.business_impact.operational_risk}</div>
                          )}
                          {risk.business_impact.compliance_risk && (
                            <div><strong>Compliance:</strong> {risk.business_impact.compliance_risk}</div>
                          )}
                          {risk.business_impact.reputational_risk && (
                            <div><strong>Reputational:</strong> {risk.business_impact.reputational_risk}</div>
                          )}
                        </div>
                      </div>
                    </div>

                    {/* Remediation Plan */}
                    <div className="mt-6">
                      <h4 className="font-medium text-gray-900 mb-3 flex items-center">
                        <WrenchScrewdriverIcon className="h-4 w-4 mr-2 text-green-500" />
                        Remediation Plan
                      </h4>
                      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                        <div>
                          <h5 className="text-sm font-medium text-red-600 mb-2">Immediate Actions</h5>
                          <ul className="text-sm space-y-1">
                            {risk.remediation_plan.immediate_actions.map((action, idx) => (
                              <li key={idx} className="text-gray-700">• {action}</li>
                            ))}
                          </ul>
                        </div>
                        <div>
                          <h5 className="text-sm font-medium text-yellow-600 mb-2">Short-term Actions</h5>
                          <ul className="text-sm space-y-1">
                            {risk.remediation_plan.short_term_actions.map((action, idx) => (
                              <li key={idx} className="text-gray-700">• {action}</li>
                            ))}
                          </ul>
                        </div>
                        <div>
                          <h5 className="text-sm font-medium text-blue-600 mb-2">Long-term Actions</h5>
                          <ul className="text-sm space-y-1">
                            {risk.remediation_plan.long_term_actions.map((action, idx) => (
                              <li key={idx} className="text-gray-700">• {action}</li>
                            ))}
                          </ul>
                        </div>
                      </div>
                      <div className="mt-4 flex space-x-4 text-sm">
                        <div><strong>Estimated Effort:</strong> <span className={getEffortColor(risk.remediation_plan.estimated_effort)}>{risk.remediation_plan.estimated_effort.toUpperCase()}</span></div>
                        <div><strong>Estimated Cost:</strong> <span className={getEffortColor(risk.remediation_plan.estimated_cost)}>{risk.remediation_plan.estimated_cost.toUpperCase()}</span></div>
                      </div>
                    </div>

                    {/* Recommendations */}
                    <div className="mt-6">
                      <h4 className="font-medium text-gray-900 mb-3 flex items-center">
                        <LightBulbIcon className="h-4 w-4 mr-2 text-yellow-500" />
                        Recommendations
                      </h4>
                      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                        <div>
                          <h5 className="text-sm font-medium text-gray-700 mb-2">Primary</h5>
                          <ul className="text-sm space-y-1">
                            {risk.recommendations.primary.map((rec, idx) => (
                              <li key={idx} className="text-gray-700">• {rec}</li>
                            ))}
                          </ul>
                        </div>
                        <div>
                          <h5 className="text-sm font-medium text-gray-700 mb-2">Secondary</h5>
                          <ul className="text-sm space-y-1">
                            {risk.recommendations.secondary.map((rec, idx) => (
                              <li key={idx} className="text-gray-700">• {rec}</li>
                            ))}
                          </ul>
                        </div>
                        <div>
                          <h5 className="text-sm font-medium text-gray-700 mb-2">Best Practices</h5>
                          <ul className="text-sm space-y-1">
                            {risk.recommendations.best_practices.map((rec, idx) => (
                              <li key={idx} className="text-gray-700">• {rec}</li>
                            ))}
                          </ul>
                        </div>
                      </div>
                    </div>

                    {/* References */}
                    <div className="mt-6">
                      <h4 className="font-medium text-gray-900 mb-3 flex items-center">
                        <BookOpenIcon className="h-4 w-4 mr-2 text-purple-500" />
                        References
                      </h4>
                      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                        {risk.references.internal_policies && risk.references.internal_policies.length > 0 && (
                          <div>
                            <h5 className="text-sm font-medium text-gray-700 mb-2">Internal Policies</h5>
                            <ul className="text-sm space-y-1">
                              {risk.references.internal_policies.map((ref, idx) => (
                                <li key={idx} className="text-gray-700">• {ref}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                        {risk.references.external_standards && risk.references.external_standards.length > 0 && (
                          <div>
                            <h5 className="text-sm font-medium text-gray-700 mb-2">External Standards</h5>
                            <ul className="text-sm space-y-1">
                              {risk.references.external_standards.map((ref, idx) => (
                                <li key={idx} className="text-gray-700">• {ref}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                        {risk.references.tools_and_resources && risk.references.tools_and_resources.length > 0 && (
                          <div>
                            <h5 className="text-sm font-medium text-gray-700 mb-2">Tools & Resources</h5>
                            <ul className="text-sm space-y-1">
                              {risk.references.tools_and_resources.map((ref, idx) => (
                                <li key={idx} className="text-gray-700">• {ref}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                        {risk.references.further_reading && risk.references.further_reading.length > 0 && (
                          <div>
                            <h5 className="text-sm font-medium text-gray-700 mb-2">Further Reading</h5>
                            <ul className="text-sm space-y-1">
                              {risk.references.further_reading.map((ref, idx) => (
                                <li key={idx} className="text-gray-700">• {ref}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Findings with Detailed Risks */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <h2 className="text-xl font-semibold text-gray-900 mb-4">Security Findings</h2>
        
        <div className="space-y-4">
          {analysis.findings.map((finding) => (
            <div key={finding.id} className="border border-gray-200 rounded-lg">
              <div 
                className="p-4 cursor-pointer hover:bg-gray-50 transition-colors"
                onClick={() => toggleFinding(finding.id)}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-3">
                    {expandedFindings.has(finding.id) ? 
                      <ChevronDownIcon className="h-5 w-5 text-gray-500" /> : 
                      <ChevronRightIcon className="h-5 w-5 text-gray-500" />
                    }
                    <h3 className="font-medium text-gray-900">{finding.title}</h3>
                    <span className={`px-2 py-1 text-xs font-medium rounded ${getRiskLevelColor(finding.severity)}`}>
                      {finding.severity.toUpperCase()}
                    </span>
                    <span className={`px-2 py-1 text-xs font-medium rounded ${getPriorityColor(finding.priority)}`}>
                      {finding.priority}
                    </span>
                  </div>
                  {finding.component && (
                    <div className="text-sm text-gray-500">Component: {finding.component}</div>
                  )}
                </div>
                <p className="mt-2 text-sm text-gray-600 ml-8">{finding.description}</p>
              </div>

              {expandedFindings.has(finding.id) && (
                <div className="border-t border-gray-200 p-4 bg-gray-50">
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                    <div>
                      <h4 className="font-medium text-gray-900 mb-2">Details</h4>
                      <div className="space-y-2 text-sm">
                        <div><strong>Source Type:</strong> {finding.source_type}</div>
                        {finding.citation_url && (
                          <div><strong>Citation:</strong> <a href={finding.citation_url} target="_blank" rel="noopener noreferrer" className="text-blue-600 hover:underline">{finding.citation_url}</a></div>
                        )}
                        {finding.citation_text && (
                          <div><strong>Citation Text:</strong> {finding.citation_text}</div>
                        )}
                        {finding.recommendation && (
                          <div><strong>Recommendation:</strong> {finding.recommendation}</div>
                        )}
                      </div>
                    </div>
                    
                    {finding.metadata?.detailed_risk && (
                      <div>
                        <h4 className="font-medium text-gray-900 mb-2">Associated Risk Details</h4>
                        <div className="text-sm text-gray-700">
                          <div><strong>Risk Score:</strong> {finding.metadata.detailed_risk.risk_score}</div>
                          <div><strong>Likelihood:</strong> {finding.metadata.detailed_risk.likelihood}</div>
                          <div><strong>Impact:</strong> {finding.metadata.detailed_risk.impact}</div>
                          <div><strong>Priority:</strong> {finding.metadata.detailed_risk.remediation_plan?.priority}</div>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
