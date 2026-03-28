'use client';

import React, { useState } from 'react';
import { ChevronDown, Copy, Check, Shield, AlertTriangle, Info } from 'lucide-react';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { vscDarkPlus } from 'react-syntax-highlighter/dist/esm/styles/prism';

interface Finding {
  id: string;
  title: string;
  description: string;
  severity: string;
  priority: string;
  component?: string;
  source_type: string;
  citation_url?: string;
  citation_text?: string;
  recommendation?: string;
  affected_features?: string[];
  stride_categories?: string[];
  owasp_categories?: string[];
  cwe_ids?: string[];
  mitre_techniques?: string[];
  metadata?: {
    risk_classification?: string;
    risk_justification?: string;
    file_path?: string;
    line_numbers?: string;
    asvs_category?: string;
    cwe_id?: string;
    mitre_attack_techniques?: string[];
    estimated_effort?: string;
    estimated_hours?: string;
    attack_vector?: {
      description?: string;
      steps?: string[];
      preconditions?: string[];
      complexity?: string;
      proof_of_concept?: string;
    };
    impact_analysis?: {
      confidentiality?: string;
      integrity?: string;
      availability?: string;
      scope?: string;
      data_sensitivity?: string;
      compliance_impact?: string;
      business_impact?: string;
    };
    recommendation_details?: {
      summary?: string;
      detailed_steps?: string[];
      fix_code?: string;
      configuration_changes?: string;
      testing_guidance?: string;
    };
    nist_functions?: Array<{
      function: string;
      description: string;
      subcategory?: string;
    }>;
    cis_controls?: Array<{
      control_id: string;
      title: string;
      implementation_status: 'implemented' | 'partial' | 'not_implemented';
    }>;
    business_context?: {
      business_unit?: string;
      data_classification?: 'public' | 'internal' | 'confidential' | 'restricted';
      regulatory_requirements?: string[];
    };
    technical_details?: {
      affected_systems?: string[];
      vulnerability_type?: string;
      exploit_maturity?: 'high' | 'medium' | 'low';
    };
    detailed_risk?: {
      risk_score: number;
      likelihood: string;
      impact: string;
      remediation_plan?: {
        priority: string;
      };
    };
  };
}

interface FindingCardAccordionProps {
  finding: Finding;
  darkMode: boolean;
}

export default function FindingCardAccordion({ finding, darkMode }: FindingCardAccordionProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [copied, setCopied] = useState(false);

  const getSeverityConfig = (severity: string) => {
    const configs: Record<string, { bg: string; text: string; border: string; icon: any }> = {
      critical: {
        bg: darkMode ? 'bg-gray-700/50' : 'bg-gray-100/50',
        text: darkMode ? 'text-gray-300' : 'text-gray-700',
        border: darkMode ? 'border-gray-600/50' : 'border-gray-300/50',
        icon: AlertTriangle
      },
      high: {
        bg: darkMode ? 'bg-gray-700/50' : 'bg-gray-100/50',
        text: darkMode ? 'text-gray-300' : 'text-gray-700',
        border: darkMode ? 'border-gray-600/50' : 'border-gray-300/50',
        icon: AlertTriangle
      },
      medium: {
        bg: darkMode ? 'bg-gray-700/50' : 'bg-gray-100/50',
        text: darkMode ? 'text-gray-300' : 'text-gray-700',
        border: darkMode ? 'border-gray-600/50' : 'border-gray-300/50',
        icon: Info
      },
      low: {
        bg: darkMode ? 'bg-gray-700/50' : 'bg-gray-100/50',
        text: darkMode ? 'text-gray-300' : 'text-gray-700',
        border: darkMode ? 'border-gray-600/50' : 'border-gray-300/50',
        icon: Shield
      }
    };
    return configs[severity.toLowerCase()] || configs.low;
  };

  const getSourceLabel = (sourceType: string) => {
    const labels: Record<string, string> = {
      internal_mandatory: 'Internal Policy',
      external_standard: 'External Standard',
      external_recommended: 'Best Practice',
      best_practice: 'Best Practice'
    };
    return labels[sourceType] || sourceType;
  };

  const handleCopyRemediation = () => {
    if (finding.recommendation && typeof navigator !== 'undefined' && navigator.clipboard) {
      navigator.clipboard.writeText(finding.recommendation);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const config = getSeverityConfig(finding.severity);
  const Icon = config.icon;

  return (
    <div
      className={`rounded-lg border transition-all ${
        darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-slate-200'
      } ${isExpanded ? 'ring-2 ring-offset-2 ' + (darkMode ? 'ring-zinc-700 ring-offset-zinc-950' : 'ring-slate-300 ring-offset-white') : ''}`}
    >
      {/* Collapsed State - Header */}
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className={`w-full p-4 flex items-center justify-between gap-4 text-left transition-all hover:${darkMode ? 'bg-zinc-800/50' : 'bg-slate-50'}`}
      >
        <div className="flex items-center gap-3 flex-1 min-w-0">
          {/* Severity Badge */}
          <div className={`flex items-center gap-2 px-3 py-1.5 rounded-md border ${config.bg} ${config.text} ${config.border}`}>
            <Icon size={16} />
            <span className="text-xs font-bold uppercase tracking-wider">{finding.severity}</span>
          </div>

          {/* Title */}
          <div className="flex-1 min-w-0">
            <h3 className={`font-semibold truncate ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              {finding.title}
            </h3>
            <div className="flex items-center gap-2 mt-1">
              <span className={`text-xs font-mono ${darkMode ? 'text-zinc-500' : 'text-slate-500'}`}>
                {finding.id}
              </span>
              <span className={`text-xs px-2 py-0.5 rounded ${darkMode ? 'bg-zinc-800 text-zinc-400' : 'bg-slate-100 text-slate-600'}`}>
                {getSourceLabel(finding.source_type)}
              </span>
              {finding.priority && (
                <span className={`text-xs px-2 py-0.5 rounded font-bold ${
                  darkMode ? 'bg-gray-700/50 text-gray-300' : 'bg-gray-100/50 text-gray-700'
                }`}>
                  {finding.priority}
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Expand Icon */}
        <ChevronDown
          size={20}
          className={`transition-transform ${isExpanded ? 'rotate-180' : ''} ${darkMode ? 'text-zinc-400' : 'text-slate-400'}`}
        />
      </button>

      {/* Expanded State - Details */}
      {isExpanded && (
        <div className={`border-t ${darkMode ? 'border-zinc-800' : 'border-slate-200'}`}>
          <div className="p-6 space-y-6">
            {/* Risk Classification Badge */}
            {finding.metadata?.risk_classification && (
              <div className={`flex items-center gap-3 p-4 rounded-lg border-l-4 ${
                darkMode ? 'bg-gray-700/50 border-gray-600' : 'bg-gray-100/50 border-gray-400'
              }`}>
                <div className={`px-3 py-1 rounded-md text-xs font-bold uppercase ${
                  darkMode ? 'bg-gray-600 text-white' : 'bg-gray-200 text-gray-800'
                }`}>
                  {finding.metadata.risk_classification === 'practical_exploit' ? '⚠️ Practical Exploit' : '🔍 Theoretical Risk'}
                </div>
                <p className={`text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-600'}`}>
                  {finding.metadata.risk_justification}
                </p>
              </div>
            )}

            {/* Location Information */}
            {(finding.metadata?.file_path || finding.component) && (
              <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800/50 border border-zinc-700' : 'bg-slate-50 border border-slate-200'}`}>
                <h4 className={`text-xs font-semibold mb-2 uppercase tracking-wide ${darkMode ? 'text-zinc-400' : 'text-slate-500'}`}>
                  📍 Location
                </h4>
                <div className="space-y-2">
                  {finding.component && (
                    <div className="flex items-center gap-2">
                      <span className={`text-xs font-medium ${darkMode ? 'text-zinc-500' : 'text-slate-500'}`}>Component:</span>
                      <code className={`text-sm px-2 py-1 rounded font-mono ${darkMode ? 'bg-gray-800 text-gray-300' : 'bg-gray-100 text-gray-700'}`}>
                        {finding.component}
                      </code>
                    </div>
                  )}
                  {finding.metadata?.file_path && (
                    <div className="flex items-center gap-2">
                      <span className={`text-xs font-medium ${darkMode ? 'text-zinc-500' : 'text-slate-500'}`}>File:</span>
                      <code className={`text-sm px-2 py-1 rounded font-mono ${darkMode ? 'bg-gray-800 text-gray-300' : 'bg-gray-100 text-gray-700'}`}>
                        {finding.metadata.file_path}
                      </code>
                    </div>
                  )}
                  {finding.metadata?.line_numbers && (
                    <div className="flex items-center gap-2">
                      <span className={`text-xs font-medium ${darkMode ? 'text-zinc-500' : 'text-slate-500'}`}>Lines:</span>
                      <code className={`text-sm px-2 py-1 rounded font-mono ${darkMode ? 'bg-gray-800 text-gray-300' : 'bg-gray-100 text-gray-700'}`}>
                        {finding.metadata.line_numbers}
                      </code>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Description */}
            <div>
              <h4 className={`text-sm font-semibold mb-2 flex items-center gap-2 ${darkMode ? 'text-zinc-300' : 'text-slate-700'}`}>
                <span className="text-lg">📋</span>
                Description
              </h4>
              <p className={`text-sm leading-relaxed ${darkMode ? 'text-zinc-400' : 'text-slate-600'}`}>
                {finding.description}
              </p>
            </div>

            {/* Attack Vector */}
            {finding.metadata?.attack_vector && (
              <div className={`p-4 rounded-lg border ${darkMode ? 'bg-gray-800/50 border-gray-700' : 'bg-gray-50 border-gray-200'}`}>
                <h4 className={`text-sm font-semibold mb-3 flex items-center gap-2 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                  <span className="text-lg">🎯</span>
                  Attack Vector
                </h4>
                {finding.metadata.attack_vector.description && (
                  <p className={`text-sm mb-3 ${darkMode ? 'text-zinc-400' : 'text-slate-700'}`}>
                    {finding.metadata.attack_vector.description}
                  </p>
                )}
                {finding.metadata.attack_vector.steps && finding.metadata.attack_vector.steps.length > 0 && (
                  <div className="mb-3">
                    <div className={`text-xs font-semibold mb-2 uppercase ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>
                      Attack Steps:
                    </div>
                    <ol className={`space-y-1 text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-700'}`}>
                      {finding.metadata.attack_vector.steps.map((step, idx) => (
                        <li key={idx} className="flex gap-2">
                          <span className={`font-mono text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>→</span>
                          {step}
                        </li>
                      ))}
                    </ol>
                  </div>
                )}
                <div className="grid grid-cols-2 gap-3 mt-3">
                  {finding.metadata.attack_vector.complexity && (
                    <div>
                      <div className={`text-xs font-semibold mb-1 ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>Complexity:</div>
                      <span className={`inline-block px-2 py-1 rounded text-xs font-medium ${
                        finding.metadata.attack_vector.complexity === 'low' 
                          ? 'bg-red-500/20 text-red-500'
                          : finding.metadata.attack_vector.complexity === 'medium'
                          ? 'bg-yellow-500/20 text-yellow-500'
                          : 'bg-green-500/20 text-green-500'
                      }`}>
                        {finding.metadata.attack_vector.complexity.toUpperCase()}
                      </span>
                    </div>
                  )}
                  {finding.metadata.attack_vector.preconditions && finding.metadata.attack_vector.preconditions.length > 0 && (
                    <div>
                      <div className={`text-xs font-semibold mb-1 ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>Preconditions:</div>
                      <div className="flex flex-wrap gap-1">
                        {finding.metadata.attack_vector.preconditions.map((pre, idx) => (
                          <span key={idx} className={`text-xs px-2 py-0.5 rounded ${darkMode ? 'bg-zinc-800 text-zinc-400' : 'bg-white text-slate-600'}`}>
                            {pre}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
                {finding.metadata.attack_vector.proof_of_concept && (
                  <div className="mt-3">
                    <div className={`text-xs font-semibold mb-2 ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>
                      Proof of Concept:
                    </div>
                    <div className={`rounded-lg overflow-hidden ${darkMode ? 'bg-zinc-950' : 'bg-slate-900'}`}>
                      <SyntaxHighlighter
                        language="bash"
                        style={vscDarkPlus}
                        customStyle={{
                          margin: 0,
                          padding: '0.75rem',
                          fontSize: '0.75rem',
                          fontFamily: 'JetBrains Mono, Fira Code, monospace'
                        }}
                      >
                        {finding.metadata.attack_vector.proof_of_concept}
                      </SyntaxHighlighter>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Impact Analysis */}
            {finding.metadata?.impact_analysis && (
              <div className={`p-4 rounded-lg border ${darkMode ? 'bg-orange-950/20 border-orange-900/50' : 'bg-orange-50 border-orange-200'}`}>
                <h4 className={`text-sm font-semibold mb-3 flex items-center gap-2 ${darkMode ? 'text-orange-400' : 'text-orange-700'}`}>
                  <span className="text-lg">💥</span>
                  Impact Analysis
                </h4>
                <div className="grid grid-cols-3 gap-3 mb-3">
                  {finding.metadata.impact_analysis.confidentiality && (
                    <div className={`p-3 rounded ${darkMode ? 'bg-zinc-900/50' : 'bg-white'}`}>
                      <div className={`text-xs font-semibold mb-1 ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>Confidentiality</div>
                      <div className={`text-sm font-bold ${
                        finding.metadata.impact_analysis.confidentiality === 'high' ? 'text-red-500' :
                        finding.metadata.impact_analysis.confidentiality === 'medium' ? 'text-yellow-500' :
                        'text-green-500'
                      }`}>
                        {finding.metadata.impact_analysis.confidentiality.toUpperCase()}
                      </div>
                    </div>
                  )}
                  {finding.metadata.impact_analysis.integrity && (
                    <div className={`p-3 rounded ${darkMode ? 'bg-zinc-900/50' : 'bg-white'}`}>
                      <div className={`text-xs font-semibold mb-1 ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>Integrity</div>
                      <div className={`text-sm font-bold ${
                        finding.metadata.impact_analysis.integrity === 'high' ? 'text-red-500' :
                        finding.metadata.impact_analysis.integrity === 'medium' ? 'text-yellow-500' :
                        'text-green-500'
                      }`}>
                        {finding.metadata.impact_analysis.integrity.toUpperCase()}
                      </div>
                    </div>
                  )}
                  {finding.metadata.impact_analysis.availability && (
                    <div className={`p-3 rounded ${darkMode ? 'bg-zinc-900/50' : 'bg-white'}`}>
                      <div className={`text-xs font-semibold mb-1 ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>Availability</div>
                      <div className={`text-sm font-bold ${
                        finding.metadata.impact_analysis.availability === 'high' ? 'text-red-500' :
                        finding.metadata.impact_analysis.availability === 'medium' ? 'text-yellow-500' :
                        'text-green-500'
                      }`}>
                        {finding.metadata.impact_analysis.availability.toUpperCase()}
                      </div>
                    </div>
                  )}
                </div>
                {finding.metadata.impact_analysis.scope && (
                  <div className="mb-2">
                    <span className={`text-xs font-semibold ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>Scope: </span>
                    <span className={`text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-700'}`}>{finding.metadata.impact_analysis.scope}</span>
                  </div>
                )}
                {finding.metadata.impact_analysis.data_sensitivity && (
                  <div className="mb-2">
                    <span className={`text-xs font-semibold ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>Data Sensitivity: </span>
                    <span className={`text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-700'}`}>{finding.metadata.impact_analysis.data_sensitivity}</span>
                  </div>
                )}
                {finding.metadata.impact_analysis.compliance_impact && (
                  <div className="mb-2">
                    <span className={`text-xs font-semibold ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>Compliance Impact: </span>
                    <span className={`text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-700'}`}>{finding.metadata.impact_analysis.compliance_impact}</span>
                  </div>
                )}
                {finding.metadata.impact_analysis.business_impact && (
                  <div className={`mt-3 p-3 rounded ${darkMode ? 'bg-red-950/30 border border-red-900/50' : 'bg-red-50 border border-red-200'}`}>
                    <div className={`text-xs font-semibold mb-1 ${darkMode ? 'text-red-400' : 'text-red-700'}`}>Business Impact:</div>
                    <p className={`text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-700'}`}>{finding.metadata.impact_analysis.business_impact}</p>
                  </div>
                )}
              </div>
            )}

            {/* Enhanced Framework Annotations */}
            {((finding.stride_categories && finding.stride_categories.length > 0) || 
              (finding.owasp_categories && finding.owasp_categories.length > 0) || 
              (finding.cwe_ids && finding.cwe_ids.length > 0) || 
              (finding.mitre_techniques && finding.mitre_techniques.length > 0)) && (
              <div className={`p-4 rounded-lg border ${darkMode ? 'bg-purple-950/20 border-purple-900/50' : 'bg-purple-50 border-purple-200'}`}>
                <h4 className={`text-sm font-semibold mb-3 flex items-center gap-2 ${darkMode ? 'text-purple-400' : 'text-purple-700'}`}>
                  <span className="text-lg">🛡️</span>
                  Framework Annotations
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                  {finding.stride_categories && finding.stride_categories.length > 0 && (
                    <div className={`p-3 rounded-lg ${darkMode ? 'bg-zinc-800/50' : 'bg-white'}`}>
                      <div className={`text-xs font-semibold mb-2 flex items-center gap-1 ${darkMode ? 'text-zinc-400' : 'text-slate-500'}`}>
                        <span className="text-red-500">🎯</span> STRIDE Threat Model
                      </div>
                      <div className="space-y-1">
                        {finding.stride_categories.map((cat, idx) => (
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
                        {finding.owasp_categories.map((cat, idx) => (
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
                        <span className="text-orange-500">⚠️</span> CWE Classification
                      </div>
                      <div className="space-y-1">
                        {finding.cwe_ids.map((cwe, idx) => (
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
                        {finding.mitre_techniques.map((tech, idx) => (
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

            {/* NIST CSF Mapping */}
            {finding.metadata?.nist_functions && (
              <div className={`p-4 rounded-lg border ${darkMode ? 'bg-blue-950/20 border-blue-900/50' : 'bg-blue-50 border-blue-200'}`}>
                <h4 className={`text-sm font-semibold mb-3 flex items-center gap-2 ${darkMode ? 'text-blue-400' : 'text-blue-700'}`}>
                  <span className="text-lg">🏛️</span>
                  NIST Cybersecurity Framework
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {finding.metadata.nist_functions.map((func: any, idx: number) => (
                    <div key={idx} className={`p-3 rounded-lg ${darkMode ? 'bg-zinc-800/50' : 'bg-white'}`}>
                      <div className={`text-xs font-semibold mb-1 ${darkMode ? 'text-blue-400' : 'text-blue-700'}`}>
                        {func.function}
                      </div>
                      <div className={`text-xs ${darkMode ? 'text-zinc-400' : 'text-slate-600'}`}>
                        {func.description}
                      </div>
                      {func.subcategory && (
                        <div className={`text-xs mt-1 px-2 py-1 rounded ${darkMode ? 'bg-blue-900/30 text-blue-400' : 'bg-blue-50 text-blue-700'}`}>
                          {func.subcategory}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* CIS Controls Mapping */}
            {finding.metadata?.cis_controls && (
              <div className={`p-4 rounded-lg border ${darkMode ? 'bg-green-950/20 border-green-900/50' : 'bg-green-50 border-green-200'}`}>
                <h4 className={`text-sm font-semibold mb-3 flex items-center gap-2 ${darkMode ? 'text-green-400' : 'text-green-700'}`}>
                  <span className="text-lg">🛡️</span>
                  CIS Controls
                </h4>
                <div className="space-y-2">
                  {finding.metadata.cis_controls.map((control: any, idx: number) => (
                    <div key={idx} className={`p-3 rounded-lg ${darkMode ? 'bg-zinc-800/50' : 'bg-white'}`}>
                      <div className="flex items-center justify-between mb-1">
                        <div className={`text-xs font-semibold ${darkMode ? 'text-green-400' : 'text-green-700'}`}>
                          {control.control_id}
                        </div>
                        <span className={`px-2 py-1 text-xs rounded ${
                          control.implementation_status === 'implemented' ? 'bg-green-100 text-green-800' :
                          control.implementation_status === 'partial' ? 'bg-yellow-100 text-yellow-800' :
                          'bg-red-100 text-red-800'
                        }`}>
                          {control.implementation_status}
                        </span>
                      </div>
                      <div className={`text-xs ${darkMode ? 'text-zinc-400' : 'text-slate-600'}`}>
                        {control.title}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Business Context */}
            {finding.metadata?.business_context && (
              <div className={`p-4 rounded-lg border ${darkMode ? 'bg-yellow-950/20 border-yellow-900/50' : 'bg-yellow-50 border-yellow-200'}`}>
                <h4 className={`text-sm font-semibold mb-3 flex items-center gap-2 ${darkMode ? 'text-yellow-400' : 'text-yellow-700'}`}>
                  <span className="text-lg">💼</span>
                  Business Context
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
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
                  {finding.metadata.business_context.regulatory_requirements && (
                    <div className="md:col-span-2">
                      <div className={`text-xs font-semibold mb-1 ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>
                        Regulatory Requirements
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {finding.metadata.business_context.regulatory_requirements.map((req: string, idx: number) => (
                          <span key={idx} className={`text-xs px-2 py-1 rounded ${darkMode ? 'bg-zinc-700 text-zinc-300' : 'bg-zinc-100 text-zinc-700'}`}>
                            {req}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Technical Details */}
            {finding.metadata?.technical_details && (
              <div className={`p-4 rounded-lg border ${darkMode ? 'bg-indigo-950/20 border-indigo-900/50' : 'bg-indigo-50 border-indigo-200'}`}>
                <h4 className={`text-sm font-semibold mb-3 flex items-center gap-2 ${darkMode ? 'text-indigo-400' : 'text-indigo-700'}`}>
                  <span className="text-lg">⚙️</span>
                  Technical Details
                </h4>
                <div className="space-y-3">
                  {finding.metadata.technical_details.affected_systems && (
                    <div>
                      <div className={`text-xs font-semibold mb-1 ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>
                        Affected Systems
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {finding.metadata.technical_details.affected_systems.map((system: string, idx: number) => (
                          <span key={idx} className={`text-xs px-2 py-1 rounded ${darkMode ? 'bg-indigo-900/30 text-indigo-400' : 'bg-indigo-50 text-indigo-700'}`}>
                            {system}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                  {finding.metadata.technical_details.vulnerability_type && (
                    <div>
                      <div className={`text-xs font-semibold mb-1 ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>
                        Vulnerability Type
                      </div>
                      <span className={`px-2 py-1 text-xs rounded ${darkMode ? 'bg-red-900/30 text-red-400' : 'bg-red-50 text-red-700'}`}>
                        {finding.metadata.technical_details.vulnerability_type}
                      </span>
                    </div>
                  )}
                  {finding.metadata.technical_details.exploit_maturity && (
                    <div>
                      <div className={`text-xs font-semibold mb-1 ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>
                        Exploit Maturity
                      </div>
                      <span className={`px-2 py-1 text-xs rounded ${
                        finding.metadata.technical_details.exploit_maturity === 'high' ? 'bg-red-100 text-red-800' :
                        finding.metadata.technical_details.exploit_maturity === 'medium' ? 'bg-yellow-100 text-yellow-800' :
                        'bg-green-100 text-green-800'
                      }`}>
                        {finding.metadata.technical_details.exploit_maturity}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Affected Features */}
            {finding.affected_features && finding.affected_features.length > 0 && (
              <div>
                <h4 className={`text-sm font-semibold mb-2 ${darkMode ? 'text-zinc-300' : 'text-slate-700'}`}>
                  Affected Features
                </h4>
                <div className="flex flex-wrap gap-2">
                  {finding.affected_features.map((feature, idx) => (
                    <span key={idx} className={`text-xs px-3 py-1.5 rounded-md ${darkMode ? 'bg-blue-500/10 text-blue-400 border border-blue-500/20' : 'bg-blue-50 text-blue-700 border border-blue-200'}`}>
                      {feature}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* Citation */}
            {finding.citation_text && (
              <div>
                <h4 className={`text-sm font-semibold mb-2 ${darkMode ? 'text-zinc-300' : 'text-slate-700'}`}>
                  Citation
                </h4>
                <blockquote className={`border-l-4 pl-4 py-2 italic text-sm ${
                  darkMode ? 'border-zinc-700 text-zinc-400 bg-zinc-800/30' : 'border-slate-300 text-slate-600 bg-slate-50'
                }`}>
                  "{finding.citation_text}"
                  {finding.citation_url && (
                    <a
                      href={finding.citation_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className={`block mt-2 text-xs not-italic ${darkMode ? 'text-blue-400 hover:text-blue-300' : 'text-blue-600 hover:text-blue-700'}`}
                    >
                      View Source →
                    </a>
                  )}
                </blockquote>
              </div>
            )}

            {/* Enhanced Remediation */}
            {(finding.recommendation || finding.metadata?.recommendation_details) && (
              <div className={`p-4 rounded-lg border ${darkMode ? 'bg-green-950/20 border-green-900/50' : 'bg-green-50 border-green-200'}`}>
                <div className="flex items-center justify-between mb-3">
                  <h4 className={`text-sm font-semibold flex items-center gap-2 ${darkMode ? 'text-green-400' : 'text-green-700'}`}>
                    <span className="text-lg">🔧</span>
                    Remediation
                  </h4>
                  {finding.metadata?.estimated_effort && (
                    <div className="flex items-center gap-2">
                      <span className={`text-xs ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>Effort:</span>
                      <span className={`px-2 py-1 rounded text-xs font-medium ${
                        finding.metadata.estimated_effort === 'high' ? 'bg-red-500/20 text-red-500' :
                        finding.metadata.estimated_effort === 'medium' ? 'bg-yellow-500/20 text-yellow-500' :
                        'bg-green-500/20 text-green-500'
                      }`}>
                        {finding.metadata.estimated_effort.toUpperCase()}
                      </span>
                      {finding.metadata.estimated_hours && (
                        <span className={`text-xs ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>
                          ({finding.metadata.estimated_hours})
                        </span>
                      )}
                    </div>
                  )}
                </div>

                {/* Summary */}
                {finding.metadata?.recommendation_details?.summary && (
                  <div className="mb-3">
                    <p className={`text-sm font-medium ${darkMode ? 'text-zinc-300' : 'text-slate-700'}`}>
                      {finding.metadata.recommendation_details.summary}
                    </p>
                  </div>
                )}

                {/* Detailed Steps */}
                {finding.metadata?.recommendation_details?.detailed_steps && finding.metadata.recommendation_details.detailed_steps.length > 0 && (
                  <div className="mb-3">
                    <div className={`text-xs font-semibold mb-2 uppercase ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>
                      Implementation Steps:
                    </div>
                    <ol className={`space-y-1.5 text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-700'}`}>
                      {finding.metadata.recommendation_details.detailed_steps.map((step, idx) => (
                        <li key={idx} className="flex gap-2">
                          <span className={`font-mono text-xs font-bold ${darkMode ? 'text-green-500' : 'text-green-600'}`}>{idx + 1}.</span>
                          {step}
                        </li>
                      ))}
                    </ol>
                  </div>
                )}

                {/* Fix Code */}
                {finding.metadata?.recommendation_details?.fix_code && (
                  <div className="mb-3">
                    <div className="flex items-center justify-between mb-2">
                      <div className={`text-xs font-semibold uppercase ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>
                        Fix Code:
                      </div>
                      <button
                        onClick={() => {
                          if (typeof navigator !== 'undefined' && navigator.clipboard) {
                            navigator.clipboard.writeText(finding.metadata?.recommendation_details?.fix_code || '');
                            setCopied(true);
                            setTimeout(() => setCopied(false), 2000);
                          }
                        }}
                        className={`flex items-center gap-1 px-2 py-1 rounded text-xs font-medium transition-all ${
                          darkMode ? 'bg-zinc-800 hover:bg-zinc-700 text-zinc-300' : 'bg-white hover:bg-slate-50 text-slate-700'
                        }`}
                      >
                        {copied ? <><Check size={12} /> Copied</> : <><Copy size={12} /> Copy</>}
                      </button>
                    </div>
                    <div className={`rounded-lg overflow-hidden ${darkMode ? 'bg-zinc-950' : 'bg-slate-900'}`}>
                      <SyntaxHighlighter
                        language="python"
                        style={vscDarkPlus}
                        customStyle={{
                          margin: 0,
                          padding: '1rem',
                          fontSize: '0.875rem',
                          fontFamily: 'JetBrains Mono, Fira Code, monospace'
                        }}
                        showLineNumbers={true}
                      >
                        {finding.metadata.recommendation_details.fix_code.replace(/```[a-z]*\n?/g, '')}
                      </SyntaxHighlighter>
                    </div>
                  </div>
                )}

                {/* Configuration Changes */}
                {finding.metadata?.recommendation_details?.configuration_changes && (
                  <div className="mb-3">
                    <div className={`text-xs font-semibold mb-2 uppercase ${darkMode ? 'text-zinc-500' : 'text-slate-600'}`}>
                      Configuration Changes:
                    </div>
                    <div className={`p-3 rounded ${darkMode ? 'bg-zinc-900/50' : 'bg-white'}`}>
                      <p className={`text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-700'}`}>
                        {finding.metadata.recommendation_details.configuration_changes}
                      </p>
                    </div>
                  </div>
                )}

                {/* Testing Guidance */}
                {finding.metadata?.recommendation_details?.testing_guidance && (
                  <div className={`p-3 rounded ${darkMode ? 'bg-blue-950/20 border border-blue-900/50' : 'bg-blue-50 border border-blue-200'}`}>
                    <div className={`text-xs font-semibold mb-1 ${darkMode ? 'text-blue-400' : 'text-blue-700'}`}>
                      Testing Guidance:
                    </div>
                    <p className={`text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-700'}`}>
                      {finding.metadata.recommendation_details.testing_guidance}
                    </p>
                  </div>
                )}

                {/* Fallback to basic recommendation */}
                {!finding.metadata?.recommendation_details && finding.recommendation && (
                  <div className={`rounded-lg overflow-hidden ${darkMode ? 'bg-zinc-950' : 'bg-slate-900'}`}>
                    <SyntaxHighlighter
                      language="markdown"
                      style={vscDarkPlus}
                      customStyle={{
                        margin: 0,
                        padding: '1rem',
                        fontSize: '0.875rem',
                        fontFamily: 'JetBrains Mono, Fira Code, monospace'
                      }}
                    >
                      {finding.recommendation}
                    </SyntaxHighlighter>
                  </div>
                )}
              </div>
            )}

            {/* ASVS & Standards Mapping */}
            {(finding.metadata?.asvs_category || finding.metadata?.cwe_id) && (
              <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800/50' : 'bg-slate-50'}`}>
                <h4 className={`text-xs font-semibold mb-3 uppercase tracking-wide ${darkMode ? 'text-zinc-400' : 'text-slate-500'}`}>
                  📚 Standards & Compliance
                </h4>
                <div className="space-y-2">
                  {finding.metadata?.asvs_category && (
                    <div className="flex items-center gap-2">
                      <span className={`text-xs font-medium ${darkMode ? 'text-zinc-500' : 'text-slate-500'}`}>ASVS:</span>
                      <code className={`text-sm px-2 py-1 rounded font-mono ${darkMode ? 'bg-gray-800 text-gray-300' : 'bg-gray-100 text-gray-700'}`}>
                        {finding.metadata.asvs_category}
                      </code>
                    </div>
                  )}
                  {finding.metadata?.cwe_id && (
                    <div className="flex items-center gap-2">
                      <span className={`text-xs font-medium ${darkMode ? 'text-zinc-500' : 'text-slate-500'}`}>CWE:</span>
                      <code className={`text-sm px-2 py-1 rounded font-mono ${darkMode ? 'bg-zinc-900 text-orange-400' : 'bg-white text-orange-600'}`}>
                        {finding.metadata.cwe_id}
                      </code>
                    </div>
                  )}
                  {finding.metadata?.mitre_attack_techniques && finding.metadata.mitre_attack_techniques.length > 0 && (
                    <div>
                      <span className={`text-xs font-medium ${darkMode ? 'text-zinc-500' : 'text-slate-500'}`}>MITRE ATT&CK:</span>
                      <div className="flex flex-wrap gap-1 mt-1">
                        {finding.metadata.mitre_attack_techniques.map((tech, idx) => (
                          <code key={idx} className={`text-xs px-2 py-1 rounded font-mono ${darkMode ? 'bg-zinc-900 text-red-400' : 'bg-white text-red-600'}`}>
                            {tech}
                          </code>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
