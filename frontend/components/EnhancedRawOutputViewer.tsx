'use client'

import React, { useState, useEffect, useCallback } from 'react'
import {
  DocumentTextIcon,
  MagnifyingGlassIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  ClipboardDocumentIcon,
  ArrowDownTrayIcon,
  FunnelIcon,
  XMarkIcon,
  InformationCircleIcon,
  CodeBracketIcon,
  ShieldCheckIcon,
} from '@heroicons/react/24/outline'

interface EnhancedRawOutputViewerProps {
  analysis: any
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
}

interface ParsedSection {
  title: string
  content: string
  type: 'owasp' | 'mitre' | 'nist' | 'cis' | 'risk' | 'architecture' | 'general'
  severity?: string
  count?: number
}

function frameworkBadge(type: string) {
  switch (type) {
    case 'owasp':
    case 'accent':
    case 'nist':
    case 'architecture':
      return 'badge-accent'
    case 'mitre':
      return 'badge-bad'
    case 'cis':
      return 'badge-ok'
    case 'risk':
      return 'badge-warn'
    default:
      return 'badge-neutral'
  }
}

function frameworkIcon(type: string) {
  const color =
    type === 'owasp'
      ? 'rgb(var(--accent))'
      : type === 'mitre'
      ? 'rgb(var(--bad))'
      : type === 'nist'
      ? 'rgb(var(--accent))'
      : type === 'cis'
      ? 'rgb(var(--ok))'
      : type === 'risk'
      ? 'rgb(var(--warn))'
      : type === 'architecture'
      ? 'rgb(var(--accent))'
      : 'rgb(var(--fg-subtle))'

  const Icon =
    type === 'owasp' || type === 'cis'
      ? ShieldCheckIcon
      : type === 'mitre' || type === 'risk' || type === 'architecture'
      ? CodeBracketIcon
      : type === 'nist'
      ? InformationCircleIcon
      : DocumentTextIcon

  return <Icon className="h-4 w-4" style={{ color }} />
}

export default function EnhancedRawOutputViewer({ analysis }: EnhancedRawOutputViewerProps) {
  const [expandedSections, setExpandedSections] = useState<Set<string>>(new Set())
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedFramework, setSelectedFramework] = useState<string>('all')
  const [showLineNumbers, setShowLineNumbers] = useState(true)
  const [parsedSections, setParsedSections] = useState<ParsedSection[]>([])

  const parseRawOutput = useCallback(() => {
    const rawOutput = analysis?.raw_llm_output || ''
    if (!rawOutput) {
      setParsedSections([])
      return
    }

    const sections: ParsedSection[] = []

    try {
      const jsonData = JSON.parse(rawOutput)

      const mapping: Array<[string, ParsedSection['type'], string]> = [
        ['owasp_findings', 'owasp', 'OWASP 2025 findings'],
        ['llm_findings', 'owasp', 'LLM security risks'],
        ['mitre_threats', 'mitre', 'MITRE ATT&CK threats'],
        ['nist_gaps', 'nist', 'NIST CSF gaps'],
        ['cis_gaps', 'cis', 'CIS controls'],
        ['vulnerabilities', 'risk', 'Vulnerabilities'],
        ['architecture_analysis', 'architecture', 'Architecture analysis'],
        ['risk_summary', 'risk', 'Risk summary'],
      ]

      const processedKeys = new Set<string>()
      mapping.forEach(([key, type, title]) => {
        if (jsonData[key] === undefined) return
        processedKeys.add(key)
        const value = jsonData[key]
        sections.push({
          title,
          content: JSON.stringify(value, null, 2),
          type,
          count: Array.isArray(value) ? value.length : undefined,
        })
      })

      const remainingData = Object.fromEntries(
        Object.entries(jsonData).filter(([key]) => !processedKeys.has(key))
      )
      if (Object.keys(remainingData).length > 0) {
        sections.push({
          title: 'Additional data',
          content: JSON.stringify(remainingData, null, 2),
          type: 'general',
        })
      }
    } catch (error) {
      const textSections = extractTextSections(rawOutput)
      sections.push(...textSections)
    }

    setParsedSections(sections)
  }, [analysis?.raw_llm_output])

  useEffect(() => {
    parseRawOutput()
  }, [parseRawOutput])

  const extractTextSections = (text: string): ParsedSection[] => {
    const sections: ParsedSection[] = []

    const sectionPatterns = [
      { pattern: /OWASP.*?Findings/gi, type: 'owasp' as const, title: 'OWASP findings' },
      { pattern: /MITRE.*?Threats/gi, type: 'mitre' as const, title: 'MITRE threats' },
      { pattern: /NIST.*?Gaps/gi, type: 'nist' as const, title: 'NIST gaps' },
      { pattern: /CIS.*?Controls/gi, type: 'cis' as const, title: 'CIS controls' },
      { pattern: /Risk.*?Summary/gi, type: 'risk' as const, title: 'Risk summary' },
      {
        pattern: /Architecture.*?Analysis/gi,
        type: 'architecture' as const,
        title: 'Architecture analysis',
      },
    ]

    sectionPatterns.forEach(({ pattern, type, title }) => {
      const matches = text.match(pattern)
      if (matches) {
        sections.push({ title, content: matches.join('\n\n'), type })
      }
    })

    if (sections.length === 0) {
      sections.push({ title: 'Raw output', content: text, type: 'general' })
    }

    return sections
  }

  const toggleSection = (title: string) => {
    const next = new Set(expandedSections)
    if (next.has(title)) next.delete(title)
    else next.add(title)
    setExpandedSections(next)
  }

  const copyToClipboard = (content: string) => {
    navigator.clipboard.writeText(content)
  }

  const downloadContent = (content: string, filename: string) => {
    const blob = new Blob([content], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  const filteredSections = parsedSections.filter((section) => {
    const matchesFramework = selectedFramework === 'all' || section.type === selectedFramework
    const matchesSearch =
      searchTerm === '' ||
      section.title.toLowerCase().includes(searchTerm.toLowerCase()) ||
      section.content.toLowerCase().includes(searchTerm.toLowerCase())
    return matchesFramework && matchesSearch
  })

  const renderContent = (content: string) => {
    const lines = content.split('\n')
    return (
      <div className="flex">
        {showLineNumbers && (
          <div className="text-right pr-3 select-none text-2xs font-mono text-fg-subtle">
            {lines.map((_, index) => (
              <div key={index}>{index + 1}</div>
            ))}
          </div>
        )}
        <pre className="flex-1 text-xs font-mono whitespace-pre-wrap text-fg">{content}</pre>
      </div>
    )
  }

  return (
    <div className="panel">
      <div className="panel-header">
        <span className="flex items-center gap-2">
          <DocumentTextIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
          Enhanced raw LLM output
        </span>
        <div className="flex items-center gap-1 normal-case tracking-normal">
          <button
            onClick={() => setShowLineNumbers(!showLineNumbers)}
            className="btn btn-outline h-7 px-2 text-2xs"
          >
            {showLineNumbers ? 'Hide lines' : 'Show lines'}
          </button>
          <button
            onClick={() => downloadContent(analysis?.raw_llm_output || '', 'raw-llm-output.txt')}
            className="btn btn-outline h-7 px-2 text-2xs"
          >
            <ArrowDownTrayIcon className="w-3 h-3" />
            Export
          </button>
        </div>
      </div>

      <div className="p-4 space-y-3">
        <div className="flex items-center gap-2">
          <div className="relative flex-1">
            <MagnifyingGlassIcon className="w-4 h-4 absolute left-2.5 top-1/2 -translate-y-1/2 text-fg-subtle" />
            <input
              type="text"
              placeholder="Search in raw output…"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="input pl-8"
            />
          </div>
          <div className="flex items-center gap-1.5">
            <FunnelIcon className="w-4 h-4 text-fg-subtle" />
            <select
              value={selectedFramework}
              onChange={(e) => setSelectedFramework(e.target.value)}
              className="input w-auto"
            >
              <option value="all">All frameworks</option>
              <option value="owasp">OWASP</option>
              <option value="mitre">MITRE</option>
              <option value="nist">NIST</option>
              <option value="cis">CIS</option>
              <option value="risk">Risk analysis</option>
              <option value="architecture">Architecture</option>
              <option value="general">General</option>
            </select>
          </div>
        </div>

        {searchTerm && (
          <div className="flex items-center justify-between text-xs">
            <p className="text-fg-muted">
              Found {filteredSections.length} section
              {filteredSections.length !== 1 ? 's' : ''} matching &ldquo;{searchTerm}&rdquo;
            </p>
            <button
              onClick={() => setSearchTerm('')}
              className="text-fg-subtle hover:text-fg transition-colors"
            >
              <XMarkIcon className="w-4 h-4" />
            </button>
          </div>
        )}

        {parsedSections.length > 0 ? (
          <div className="space-y-2">
            {filteredSections.map((section) => {
              const isExpanded = expandedSections.has(section.title)
              return (
                <div key={section.title} className="panel">
                  <div className="panel-header">
                    <button
                      type="button"
                      onClick={() => toggleSection(section.title)}
                      className="flex items-center gap-2 flex-1 min-w-0 normal-case tracking-normal"
                    >
                      {isExpanded ? (
                        <ChevronDownIcon className="h-3.5 w-3.5 text-fg-subtle" />
                      ) : (
                        <ChevronRightIcon className="h-3.5 w-3.5 text-fg-subtle" />
                      )}
                      {frameworkIcon(section.type)}
                      <h3 className="text-xs font-semibold text-fg uppercase tracking-wider">
                        {section.title}
                      </h3>
                      {section.count !== undefined && (
                        <span className={`badge ${frameworkBadge(section.type)}`}>
                          {section.count} items
                        </span>
                      )}
                    </button>
                    <div className="flex items-center gap-1 normal-case tracking-normal">
                      <button
                        onClick={(e) => {
                          e.stopPropagation()
                          copyToClipboard(section.content)
                        }}
                        className="h-6 w-6 inline-flex items-center justify-center rounded text-fg-subtle hover:text-fg hover:bg-panel transition-colors"
                        title="Copy"
                      >
                        <ClipboardDocumentIcon className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={(e) => {
                          e.stopPropagation()
                          downloadContent(
                            section.content,
                            `${section.title.toLowerCase().replace(/\s+/g, '-')}.txt`
                          )
                        }}
                        className="h-6 w-6 inline-flex items-center justify-center rounded text-fg-subtle hover:text-fg hover:bg-panel transition-colors"
                        title="Download"
                      >
                        <ArrowDownTrayIcon className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>

                  {isExpanded && (
                    <div className="p-3 max-h-96 overflow-y-auto bg-panel-2">
                      {renderContent(section.content)}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        ) : (
          <div className="text-center py-8 text-fg-muted">
            <DocumentTextIcon className="h-10 w-10 mx-auto mb-2 text-fg-subtle" />
            <p className="text-sm font-medium text-fg">No raw output available</p>
            <p className="text-xs mt-1">Raw LLM output is not available for this analysis.</p>
          </div>
        )}

        <div className="panel">
          <div className="panel-body flex items-start gap-2">
            <InformationCircleIcon
              className="w-4 h-4 flex-shrink-0 mt-0.5"
              style={{ color: 'rgb(var(--accent))' }}
            />
            <div>
              <p className="text-xs font-medium text-fg">About raw output</p>
              <p className="text-xs text-fg-muted mt-0.5">
                Complete, unprocessed output from the LLM analysis. It contains structured data
                from multiple security frameworks (OWASP 2025, MITRE ATT&CK, NIST CSF, CIS
                Controls) along with risk assessments and architecture insights. Use the search and
                filter controls to explore specific sections.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
