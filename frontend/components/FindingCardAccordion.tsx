'use client'

import React, { useState } from 'react'
import { ChevronDown, Copy, Check, Shield, AlertTriangle, Info } from 'lucide-react'
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter'
import { vscDarkPlus } from 'react-syntax-highlighter/dist/esm/styles/prism'

interface Finding {
  id: string
  title: string
  description: string
  severity: string
  priority: string
  component?: string
  source_type: string
  citation_url?: string
  citation_text?: string
  recommendation?: string
  affected_features?: string[]
  stride_categories?: string[]
  owasp_categories?: string[]
  cwe_ids?: string[]
  mitre_techniques?: string[]
  metadata?: {
    risk_classification?: string
    risk_justification?: string
    file_path?: string
    line_numbers?: string
    asvs_category?: string
    cwe_id?: string
    mitre_attack_techniques?: string[]
    estimated_effort?: string
    estimated_hours?: string
    attack_vector?: {
      description?: string
      steps?: string[]
      preconditions?: string[]
      complexity?: string
      proof_of_concept?: string
    }
    impact_analysis?: {
      confidentiality?: string
      integrity?: string
      availability?: string
      scope?: string
      data_sensitivity?: string
      compliance_impact?: string
      business_impact?: string
    }
    recommendation_details?: {
      summary?: string
      detailed_steps?: string[]
      fix_code?: string
      configuration_changes?: string
      testing_guidance?: string
    }
    nist_functions?: Array<{
      function: string
      description: string
      subcategory?: string
    }>
    cis_controls?: Array<{
      control_id: string
      title: string
      implementation_status: 'implemented' | 'partial' | 'not_implemented'
    }>
    business_context?: {
      business_unit?: string
      data_classification?: 'public' | 'internal' | 'confidential' | 'restricted'
      regulatory_requirements?: string[]
    }
    technical_details?: {
      affected_systems?: string[]
      vulnerability_type?: string
      exploit_maturity?: 'high' | 'medium' | 'low'
    }
    detailed_risk?: {
      risk_score: number
      likelihood: string
      impact: string
      remediation_plan?: {
        priority: string
      }
    }
  }
}

interface FindingCardAccordionProps {
  finding: Finding
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
}

function severityBadge(severity: string) {
  switch (severity?.toLowerCase()) {
    case 'critical':
      return 'badge-crit'
    case 'high':
      return 'badge-bad'
    case 'medium':
      return 'badge-warn'
    case 'low':
      return 'badge-ok'
    default:
      return 'badge-neutral'
  }
}

function severityIcon(severity: string) {
  switch (severity?.toLowerCase()) {
    case 'critical':
    case 'high':
      return AlertTriangle
    case 'medium':
      return Info
    default:
      return Shield
  }
}

function levelBadge(level?: string) {
  switch (level?.toLowerCase()) {
    case 'high':
      return 'badge-bad'
    case 'medium':
      return 'badge-warn'
    case 'low':
      return 'badge-ok'
    default:
      return 'badge-neutral'
  }
}

function effortBadge(effort?: string) {
  switch (effort?.toLowerCase()) {
    case 'low':
      return 'badge-ok'
    case 'medium':
      return 'badge-warn'
    case 'high':
      return 'badge-bad'
    default:
      return 'badge-neutral'
  }
}

function implBadge(status?: string) {
  switch (status) {
    case 'implemented':
      return 'badge-ok'
    case 'partial':
      return 'badge-warn'
    case 'not_implemented':
      return 'badge-bad'
    default:
      return 'badge-neutral'
  }
}

function classificationBadge(value?: string) {
  switch (value) {
    case 'public':
      return 'badge-ok'
    case 'internal':
      return 'badge-accent'
    case 'confidential':
      return 'badge-warn'
    case 'restricted':
      return 'badge-bad'
    default:
      return 'badge-neutral'
  }
}

function getSourceLabel(sourceType: string) {
  const labels: Record<string, string> = {
    internal_mandatory: 'Internal policy',
    external_standard: 'External standard',
    external_recommended: 'Best practice',
    best_practice: 'Best practice',
  }
  return labels[sourceType] || sourceType
}

function SectionHeading({ label }: { label: string }) {
  return (
    <h4 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-2">
      {label}
    </h4>
  )
}

export default function FindingCardAccordion({ finding }: FindingCardAccordionProps) {
  const [isExpanded, setIsExpanded] = useState(false)
  const [copied, setCopied] = useState(false)

  const handleCopyRemediation = () => {
    if (finding.recommendation && typeof navigator !== 'undefined' && navigator.clipboard) {
      navigator.clipboard.writeText(finding.recommendation)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    }
  }

  const Icon = severityIcon(finding.severity)

  return (
    <div
      className={`panel transition-all ${
        isExpanded ? 'ring-1 ring-accent/40 border-accent/40' : ''
      }`}
    >
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full p-3 flex items-center justify-between gap-3 text-left hover:bg-panel-2 transition-colors"
      >
        <div className="flex items-center gap-2 flex-1 min-w-0">
          <span className={`badge ${severityBadge(finding.severity)}`}>
            <Icon size={12} />
            {finding.severity}
          </span>

          <div className="flex-1 min-w-0">
            <h3 className="text-sm font-semibold text-fg truncate">{finding.title}</h3>
            <div className="flex items-center gap-1.5 mt-0.5 flex-wrap">
              <span className="text-2xs font-mono text-fg-subtle">{finding.id}</span>
              <span className="badge badge-neutral">{getSourceLabel(finding.source_type)}</span>
              {finding.priority && (
                <span className="badge badge-accent">{finding.priority}</span>
              )}
            </div>
          </div>
        </div>

        <ChevronDown
          size={16}
          className={`transition-transform flex-shrink-0 text-fg-subtle ${
            isExpanded ? 'rotate-180' : ''
          }`}
        />
      </button>

      {isExpanded && (
        <div className="border-t border-border">
          <div className="p-4 space-y-4">
            {finding.metadata?.risk_classification && (
              <div className="panel flex items-center gap-3 p-3">
                <span className="badge badge-neutral">
                  {finding.metadata.risk_classification === 'practical_exploit'
                    ? 'Practical exploit'
                    : 'Theoretical risk'}
                </span>
                {finding.metadata.risk_justification && (
                  <p className="text-xs text-fg-muted">{finding.metadata.risk_justification}</p>
                )}
              </div>
            )}

            {(finding.metadata?.file_path || finding.component) && (
              <div className="panel p-3">
                <SectionHeading label="Location" />
                <div className="space-y-1.5">
                  {finding.component && (
                    <div className="flex items-center gap-2 text-xs">
                      <span className="text-fg-subtle">Component:</span>
                      <code className="kbd">{finding.component}</code>
                    </div>
                  )}
                  {finding.metadata?.file_path && (
                    <div className="flex items-center gap-2 text-xs">
                      <span className="text-fg-subtle">File:</span>
                      <code className="kbd">{finding.metadata.file_path}</code>
                    </div>
                  )}
                  {finding.metadata?.line_numbers && (
                    <div className="flex items-center gap-2 text-xs">
                      <span className="text-fg-subtle">Lines:</span>
                      <code className="kbd">{finding.metadata.line_numbers}</code>
                    </div>
                  )}
                </div>
              </div>
            )}

            <div>
              <SectionHeading label="Description" />
              <p className="text-xs text-fg-muted leading-relaxed">{finding.description}</p>
            </div>

            {finding.metadata?.attack_vector && (
              <div className="panel p-3">
                <SectionHeading label="Attack vector" />
                {finding.metadata.attack_vector.description && (
                  <p className="text-xs text-fg-muted mb-2">
                    {finding.metadata.attack_vector.description}
                  </p>
                )}
                {finding.metadata.attack_vector.steps &&
                  finding.metadata.attack_vector.steps.length > 0 && (
                    <div className="mb-2">
                      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                        Attack steps
                      </div>
                      <ol className="space-y-1 text-xs text-fg-muted">
                        {finding.metadata.attack_vector.steps.map((step, idx) => (
                          <li key={idx} className="flex gap-1.5">
                            <span className="font-mono text-fg-subtle">→</span>
                            <span>{step}</span>
                          </li>
                        ))}
                      </ol>
                    </div>
                  )}
                <div className="grid grid-cols-2 gap-2 mt-2">
                  {finding.metadata.attack_vector.complexity && (
                    <div>
                      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                        Complexity
                      </div>
                      <span
                        className={`badge ${levelBadge(finding.metadata.attack_vector.complexity)}`}
                      >
                        {finding.metadata.attack_vector.complexity.toUpperCase()}
                      </span>
                    </div>
                  )}
                  {finding.metadata.attack_vector.preconditions &&
                    finding.metadata.attack_vector.preconditions.length > 0 && (
                      <div>
                        <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                          Preconditions
                        </div>
                        <div className="flex flex-wrap gap-1">
                          {finding.metadata.attack_vector.preconditions.map((pre, idx) => (
                            <span key={idx} className="badge badge-neutral">
                              {pre}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                </div>
                {finding.metadata.attack_vector.proof_of_concept && (
                  <div className="mt-3">
                    <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                      Proof of concept
                    </div>
                    <div className="rounded border border-border overflow-hidden">
                      <SyntaxHighlighter
                        language="bash"
                        style={vscDarkPlus}
                        customStyle={{
                          margin: 0,
                          padding: '0.75rem',
                          fontSize: '0.75rem',
                          fontFamily: 'var(--font-mono, JetBrains Mono, Fira Code, monospace)',
                          background: 'rgb(var(--panel-2))',
                        }}
                      >
                        {finding.metadata.attack_vector.proof_of_concept}
                      </SyntaxHighlighter>
                    </div>
                  </div>
                )}
              </div>
            )}

            {finding.metadata?.impact_analysis && (
              <div className="panel p-3">
                <SectionHeading label="Impact analysis" />
                <div className="grid grid-cols-3 gap-2 mb-2">
                  {(['confidentiality', 'integrity', 'availability'] as const).map((dim) => {
                    const value = finding.metadata?.impact_analysis?.[dim]
                    if (!value) return null
                    return (
                      <div key={dim} className="panel p-2">
                        <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                          {dim}
                        </div>
                        <span className={`badge ${levelBadge(value)}`}>{value.toUpperCase()}</span>
                      </div>
                    )
                  })}
                </div>
                {finding.metadata.impact_analysis.scope && (
                  <p className="text-xs mb-1">
                    <span className="text-fg-subtle">Scope: </span>
                    <span className="text-fg-muted">{finding.metadata.impact_analysis.scope}</span>
                  </p>
                )}
                {finding.metadata.impact_analysis.data_sensitivity && (
                  <p className="text-xs mb-1">
                    <span className="text-fg-subtle">Data sensitivity: </span>
                    <span className="text-fg-muted">
                      {finding.metadata.impact_analysis.data_sensitivity}
                    </span>
                  </p>
                )}
                {finding.metadata.impact_analysis.compliance_impact && (
                  <p className="text-xs mb-1">
                    <span className="text-fg-subtle">Compliance impact: </span>
                    <span className="text-fg-muted">
                      {finding.metadata.impact_analysis.compliance_impact}
                    </span>
                  </p>
                )}
                {finding.metadata.impact_analysis.business_impact && (
                  <div className="panel p-2 mt-2">
                    <div className="text-2xs font-semibold uppercase tracking-wider mb-1"
                         style={{ color: 'rgb(var(--bad))' }}>
                      Business impact
                    </div>
                    <p className="text-xs text-fg-muted">
                      {finding.metadata.impact_analysis.business_impact}
                    </p>
                  </div>
                )}
              </div>
            )}

            {((finding.stride_categories && finding.stride_categories.length > 0) ||
              (finding.owasp_categories && finding.owasp_categories.length > 0) ||
              (finding.cwe_ids && finding.cwe_ids.length > 0) ||
              (finding.mitre_techniques && finding.mitre_techniques.length > 0)) && (
              <div className="panel p-3">
                <SectionHeading label="Framework annotations" />
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {finding.stride_categories && finding.stride_categories.length > 0 && (
                    <div className="panel p-2">
                      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
                        STRIDE
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {finding.stride_categories.map((cat, idx) => (
                          <span key={idx} className="badge badge-bad">
                            {cat}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                  {finding.owasp_categories && finding.owasp_categories.length > 0 && (
                    <div className="panel p-2">
                      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
                        OWASP 2025
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {finding.owasp_categories.map((cat, idx) => (
                          <span key={idx} className="badge badge-accent">
                            {cat}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                  {finding.cwe_ids && finding.cwe_ids.length > 0 && (
                    <div className="panel p-2">
                      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
                        CWE
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {finding.cwe_ids.map((cwe, idx) => (
                          <code key={idx} className="kbd">
                            {cwe}
                          </code>
                        ))}
                      </div>
                    </div>
                  )}
                  {finding.mitre_techniques && finding.mitre_techniques.length > 0 && (
                    <div className="panel p-2">
                      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
                        MITRE ATT&amp;CK
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {finding.mitre_techniques.map((tech, idx) => (
                          <code key={idx} className="kbd">
                            {tech}
                          </code>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {finding.metadata?.nist_functions && (
              <div className="panel p-3">
                <SectionHeading label="NIST cybersecurity framework" />
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {finding.metadata.nist_functions.map((func, idx) => (
                    <div key={idx} className="panel p-2">
                      <div className="text-2xs font-semibold text-fg mb-0.5 uppercase tracking-wider">
                        {func.function}
                      </div>
                      <div className="text-xs text-fg-muted">{func.description}</div>
                      {func.subcategory && (
                        <span className="badge badge-accent mt-1.5">{func.subcategory}</span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {finding.metadata?.cis_controls && (
              <div className="panel p-3">
                <SectionHeading label="CIS controls" />
                <div className="space-y-1.5">
                  {finding.metadata.cis_controls.map((control, idx) => (
                    <div key={idx} className="panel p-2">
                      <div className="flex items-center justify-between mb-0.5 gap-2">
                        <div className="text-xs font-semibold text-fg">{control.control_id}</div>
                        <span className={`badge ${implBadge(control.implementation_status)}`}>
                          {control.implementation_status.replace('_', ' ')}
                        </span>
                      </div>
                      <div className="text-xs text-fg-muted">{control.title}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {finding.metadata?.business_context && (
              <div className="panel p-3">
                <SectionHeading label="Business context" />
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {finding.metadata.business_context.business_unit && (
                    <div>
                      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-0.5">
                        Business unit
                      </div>
                      <div className="text-xs text-fg-muted">
                        {finding.metadata.business_context.business_unit}
                      </div>
                    </div>
                  )}
                  {finding.metadata.business_context.data_classification && (
                    <div>
                      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-0.5">
                        Data classification
                      </div>
                      <span
                        className={`badge ${classificationBadge(
                          finding.metadata.business_context.data_classification
                        )}`}
                      >
                        {finding.metadata.business_context.data_classification}
                      </span>
                    </div>
                  )}
                  {finding.metadata.business_context.regulatory_requirements && (
                    <div className="md:col-span-2">
                      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                        Regulatory requirements
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {finding.metadata.business_context.regulatory_requirements.map(
                          (req, idx) => (
                            <span key={idx} className="badge badge-neutral">
                              {req}
                            </span>
                          )
                        )}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {finding.metadata?.technical_details && (
              <div className="panel p-3">
                <SectionHeading label="Technical details" />
                <div className="space-y-2">
                  {finding.metadata.technical_details.affected_systems && (
                    <div>
                      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                        Affected systems
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {finding.metadata.technical_details.affected_systems.map(
                          (system, idx) => (
                            <span key={idx} className="badge badge-accent">
                              {system}
                            </span>
                          )
                        )}
                      </div>
                    </div>
                  )}
                  {finding.metadata.technical_details.vulnerability_type && (
                    <div>
                      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-0.5">
                        Vulnerability type
                      </div>
                      <span className="badge badge-bad">
                        {finding.metadata.technical_details.vulnerability_type}
                      </span>
                    </div>
                  )}
                  {finding.metadata.technical_details.exploit_maturity && (
                    <div>
                      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-0.5">
                        Exploit maturity
                      </div>
                      <span
                        className={`badge ${levelBadge(
                          finding.metadata.technical_details.exploit_maturity
                        )}`}
                      >
                        {finding.metadata.technical_details.exploit_maturity}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            )}

            {finding.affected_features && finding.affected_features.length > 0 && (
              <div>
                <SectionHeading label="Affected features" />
                <div className="flex flex-wrap gap-1">
                  {finding.affected_features.map((feature, idx) => (
                    <span key={idx} className="badge badge-accent">
                      {feature}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {finding.citation_text && (
              <div>
                <SectionHeading label="Citation" />
                <blockquote className="border-l-2 border-accent pl-3 py-1.5 italic text-xs text-fg-muted bg-panel-2 rounded-r">
                  &ldquo;{finding.citation_text}&rdquo;
                  {finding.citation_url && (
                    <a
                      href={finding.citation_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="block mt-1.5 text-2xs not-italic text-accent hover:underline"
                    >
                      View source →
                    </a>
                  )}
                </blockquote>
              </div>
            )}

            {(finding.recommendation || finding.metadata?.recommendation_details) && (
              <div className="panel p-3">
                <div className="flex items-center justify-between mb-2 gap-2">
                  <SectionHeading label="Remediation" />
                  {finding.metadata?.estimated_effort && (
                    <div className="flex items-center gap-1.5">
                      <span className="text-2xs text-fg-subtle">Effort</span>
                      <span className={`badge ${effortBadge(finding.metadata.estimated_effort)}`}>
                        {finding.metadata.estimated_effort.toUpperCase()}
                      </span>
                      {finding.metadata.estimated_hours && (
                        <span className="text-2xs text-fg-subtle">
                          ({finding.metadata.estimated_hours})
                        </span>
                      )}
                    </div>
                  )}
                </div>

                {finding.metadata?.recommendation_details?.summary && (
                  <p className="text-xs font-medium text-fg mb-2">
                    {finding.metadata.recommendation_details.summary}
                  </p>
                )}

                {finding.metadata?.recommendation_details?.detailed_steps &&
                  finding.metadata.recommendation_details.detailed_steps.length > 0 && (
                    <div className="mb-2">
                      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                        Implementation steps
                      </div>
                      <ol className="space-y-1 text-xs text-fg-muted">
                        {finding.metadata.recommendation_details.detailed_steps.map((step, idx) => (
                          <li key={idx} className="flex gap-1.5">
                            <span
                              className="font-mono font-semibold tabular-nums"
                              style={{ color: 'rgb(var(--ok))' }}
                            >
                              {idx + 1}.
                            </span>
                            <span>{step}</span>
                          </li>
                        ))}
                      </ol>
                    </div>
                  )}

                {finding.metadata?.recommendation_details?.fix_code && (
                  <div className="mb-2">
                    <div className="flex items-center justify-between mb-1">
                      <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
                        Fix code
                      </div>
                      <button
                        onClick={() => {
                          if (typeof navigator !== 'undefined' && navigator.clipboard) {
                            navigator.clipboard.writeText(
                              finding.metadata?.recommendation_details?.fix_code || ''
                            )
                            setCopied(true)
                            setTimeout(() => setCopied(false), 2000)
                          }
                        }}
                        className="btn btn-outline h-6 px-2 text-2xs"
                      >
                        {copied ? (
                          <>
                            <Check size={10} /> Copied
                          </>
                        ) : (
                          <>
                            <Copy size={10} /> Copy
                          </>
                        )}
                      </button>
                    </div>
                    <div className="rounded border border-border overflow-hidden">
                      <SyntaxHighlighter
                        language="python"
                        style={vscDarkPlus}
                        customStyle={{
                          margin: 0,
                          padding: '0.75rem',
                          fontSize: '0.75rem',
                          fontFamily: 'var(--font-mono, JetBrains Mono, Fira Code, monospace)',
                          background: 'rgb(var(--panel-2))',
                        }}
                        showLineNumbers={true}
                      >
                        {finding.metadata.recommendation_details.fix_code.replace(
                          /```[a-z]*\n?/g,
                          ''
                        )}
                      </SyntaxHighlighter>
                    </div>
                  </div>
                )}

                {finding.metadata?.recommendation_details?.configuration_changes && (
                  <div className="mb-2">
                    <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
                      Configuration changes
                    </div>
                    <div className="panel p-2">
                      <p className="text-xs text-fg-muted">
                        {finding.metadata.recommendation_details.configuration_changes}
                      </p>
                    </div>
                  </div>
                )}

                {finding.metadata?.recommendation_details?.testing_guidance && (
                  <div className="panel p-2">
                    <div
                      className="text-2xs font-semibold uppercase tracking-wider mb-0.5"
                      style={{ color: 'rgb(var(--accent))' }}
                    >
                      Testing guidance
                    </div>
                    <p className="text-xs text-fg-muted">
                      {finding.metadata.recommendation_details.testing_guidance}
                    </p>
                  </div>
                )}

                {!finding.metadata?.recommendation_details && finding.recommendation && (
                  <div className="rounded border border-border overflow-hidden">
                    <SyntaxHighlighter
                      language="markdown"
                      style={vscDarkPlus}
                      customStyle={{
                        margin: 0,
                        padding: '0.75rem',
                        fontSize: '0.75rem',
                        fontFamily: 'var(--font-mono, JetBrains Mono, Fira Code, monospace)',
                        background: 'rgb(var(--panel-2))',
                      }}
                    >
                      {finding.recommendation}
                    </SyntaxHighlighter>
                  </div>
                )}
              </div>
            )}

            {(finding.metadata?.asvs_category || finding.metadata?.cwe_id) && (
              <div className="panel p-3">
                <SectionHeading label="Standards & compliance" />
                <div className="space-y-1.5">
                  {finding.metadata?.asvs_category && (
                    <div className="flex items-center gap-2 text-xs">
                      <span className="text-fg-subtle">ASVS:</span>
                      <code className="kbd">{finding.metadata.asvs_category}</code>
                    </div>
                  )}
                  {finding.metadata?.cwe_id && (
                    <div className="flex items-center gap-2 text-xs">
                      <span className="text-fg-subtle">CWE:</span>
                      <code className="kbd">{finding.metadata.cwe_id}</code>
                    </div>
                  )}
                  {finding.metadata?.mitre_attack_techniques &&
                    finding.metadata.mitre_attack_techniques.length > 0 && (
                      <div>
                        <span className="text-xs text-fg-subtle">MITRE ATT&amp;CK:</span>
                        <div className="flex flex-wrap gap-1 mt-1">
                          {finding.metadata.mitre_attack_techniques.map((tech, idx) => (
                            <code key={idx} className="kbd">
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
  )
}
