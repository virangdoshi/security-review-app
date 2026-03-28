'use client'

import React, { useState, useEffect } from 'react'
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
  ShieldCheckIcon
} from '@heroicons/react/24/outline'

interface EnhancedRawOutputViewerProps {
  analysis: any
  darkMode?: boolean
}

interface ParsedSection {
  title: string
  content: string
  type: 'owasp' | 'mitre' | 'nist' | 'cis' | 'risk' | 'architecture' | 'general'
  severity?: string
  count?: number
}

export default function EnhancedRawOutputViewer({ analysis, darkMode = false }: EnhancedRawOutputViewerProps) {
  const [expandedSections, setExpandedSections] = useState<Set<string>>(new Set())
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedFramework, setSelectedFramework] = useState<string>('all')
  const [showLineNumbers, setShowLineNumbers] = useState(true)
  const [parsedSections, setParsedSections] = useState<ParsedSection[]>([])

  useEffect(() => {
    parseRawOutput()
  }, [analysis?.raw_llm_output])

  const parseRawOutput = () => {
    const rawOutput = analysis?.raw_llm_output || ''
    if (!rawOutput) {
      setParsedSections([])
      return
    }

    const sections: ParsedSection[] = []

    try {
      // Try to parse as JSON first
      const jsonData = JSON.parse(rawOutput)
      
      // Extract different framework sections
      if (jsonData.owasp_findings) {
        sections.push({
          title: 'OWASP 2025 Findings',
          content: JSON.stringify(jsonData.owasp_findings, null, 2),
          type: 'owasp',
          count: jsonData.owasp_findings.length
        })
      }

      if (jsonData.llm_findings) {
        sections.push({
          title: 'LLM Security Risks',
          content: JSON.stringify(jsonData.llm_findings, null, 2),
          type: 'owasp',
          count: jsonData.llm_findings.length
        })
      }

      if (jsonData.mitre_threats) {
        sections.push({
          title: 'MITRE ATT&CK Threats',
          content: JSON.stringify(jsonData.mitre_threats, null, 2),
          type: 'mitre',
          count: jsonData.mitre_threats.length
        })
      }

      if (jsonData.nist_gaps) {
        sections.push({
          title: 'NIST CSF Gaps',
          content: JSON.stringify(jsonData.nist_gaps, null, 2),
          type: 'nist',
          count: jsonData.nist_gaps.length
        })
      }

      if (jsonData.cis_gaps) {
        sections.push({
          title: 'CIS Controls',
          content: JSON.stringify(jsonData.cis_gaps, null, 2),
          type: 'cis',
          count: jsonData.cis_gaps.length
        })
      }

      if (jsonData.vulnerabilities) {
        sections.push({
          title: 'Vulnerabilities',
          content: JSON.stringify(jsonData.vulnerabilities, null, 2),
          type: 'risk',
          count: jsonData.vulnerabilities.length
        })
      }

      if (jsonData.architecture_analysis) {
        sections.push({
          title: 'Architecture Analysis',
          content: JSON.stringify(jsonData.architecture_analysis, null, 2),
          type: 'architecture'
        })
      }

      if (jsonData.risk_summary) {
        sections.push({
          title: 'Risk Summary',
          content: JSON.stringify(jsonData.risk_summary, null, 2),
          type: 'risk'
        })
      }

      // Add any remaining data as general
      const processedKeys = new Set(['owasp_findings', 'llm_findings', 'mitre_threats', 'nist_gaps', 'cis_gaps', 'vulnerabilities', 'architecture_analysis', 'risk_summary'])
      const remainingData = Object.fromEntries(
        Object.entries(jsonData).filter(([key]) => !processedKeys.has(key))
      )
      
      if (Object.keys(remainingData).length > 0) {
        sections.push({
          title: 'Additional Data',
          content: JSON.stringify(remainingData, null, 2),
          type: 'general'
        })
      }

    } catch (error) {
      // If JSON parsing fails, treat as plain text and try to extract sections
      const textSections = extractTextSections(rawOutput)
      sections.push(...textSections)
    }

    setParsedSections(sections)
  }

  const extractTextSections = (text: string): ParsedSection[] => {
    const sections: ParsedSection[] = []
    
    // Look for common section headers
    const sectionPatterns = [
      { pattern: /OWASP.*?Findings/gi, type: 'owasp' as const, title: 'OWASP Findings' },
      { pattern: /MITRE.*?Threats/gi, type: 'mitre' as const, title: 'MITRE Threats' },
      { pattern: /NIST.*?Gaps/gi, type: 'nist' as const, title: 'NIST Gaps' },
      { pattern: /CIS.*?Controls/gi, type: 'cis' as const, title: 'CIS Controls' },
      { pattern: /Risk.*?Summary/gi, type: 'risk' as const, title: 'Risk Summary' },
      { pattern: /Architecture.*?Analysis/gi, type: 'architecture' as const, title: 'Architecture Analysis' }
    ]

    sectionPatterns.forEach(({ pattern, type, title }) => {
      const matches = text.match(pattern)
      if (matches) {
        sections.push({
          title,
          content: matches.join('\n\n'),
          type
        })
      }
    })

    // If no structured sections found, add the entire text
    if (sections.length === 0) {
      sections.push({
        title: 'Raw Output',
        content: text,
        type: 'general'
      })
    }

    return sections
  }

  const toggleSection = (sectionTitle: string) => {
    const newExpanded = new Set(expandedSections)
    if (newExpanded.has(sectionTitle)) {
      newExpanded.delete(sectionTitle)
    } else {
      newExpanded.add(sectionTitle)
    }
    setExpandedSections(newExpanded)
  }

  const getFrameworkIcon = (type: string) => {
    switch (type) {
      case 'owasp': return <ShieldCheckIcon className="h-4 w-4 text-purple-500" />
      case 'mitre': return <CodeBracketIcon className="h-4 w-4 text-red-500" />
      case 'nist': return <InformationCircleIcon className="h-4 w-4 text-blue-500" />
      case 'cis': return <ShieldCheckIcon className="h-4 w-4 text-green-500" />
      case 'risk': return <CodeBracketIcon className="h-4 w-4 text-orange-500" />
      case 'architecture': return <CodeBracketIcon className="h-4 w-4 text-indigo-500" />
      default: return <DocumentTextIcon className="h-4 w-4 text-gray-500" />
    }
  }

  const getFrameworkColor = (type: string) => {
    switch (type) {
      case 'owasp': return 'bg-purple-100 text-purple-800 border-purple-200'
      case 'mitre': return 'bg-red-100 text-red-800 border-red-200'
      case 'nist': return 'bg-blue-100 text-blue-800 border-blue-200'
      case 'cis': return 'bg-green-100 text-green-800 border-green-200'
      case 'risk': return 'bg-orange-100 text-orange-800 border-orange-200'
      case 'architecture': return 'bg-indigo-100 text-indigo-800 border-indigo-200'
      default: return 'bg-gray-100 text-gray-800 border-gray-200'
    }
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

  const filterSections = () => {
    return parsedSections.filter(section => {
      const matchesFramework = selectedFramework === 'all' || section.type === selectedFramework
      const matchesSearch = searchTerm === '' || 
        section.title.toLowerCase().includes(searchTerm.toLowerCase()) ||
        section.content.toLowerCase().includes(searchTerm.toLowerCase())
      return matchesFramework && matchesSearch
    })
  }

  const renderContentWithLineNumbers = (content: string) => {
    const lines = content.split('\n')
    return (
      <div className="flex">
        {showLineNumbers && (
          <div className={`text-right pr-4 select-none ${darkMode ? 'text-gray-500' : 'text-gray-400'} text-xs font-mono`}>
            {lines.map((_, index) => (
              <div key={index}>{index + 1}</div>
            ))}
          </div>
        )}
        <div className="flex-1">
          <pre className={`text-xs font-mono whitespace-pre-wrap ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
            {content}
          </pre>
        </div>
      </div>
    )
  }

  const filteredSections = filterSections()

  return (
    <div className={`rounded-lg border p-6 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-gray-200'}`}>
      <div className="flex items-center justify-between mb-4">
        <h2 className={`text-xl font-bold flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
          <DocumentTextIcon className="h-6 w-6 text-indigo-500" />
          Enhanced Raw LLM Output
        </h2>
        <div className="flex items-center space-x-2">
          <button
            onClick={() => setShowLineNumbers(!showLineNumbers)}
            className={`px-3 py-1 text-xs font-medium rounded border ${
              darkMode ? 'bg-zinc-800 border-zinc-700 text-zinc-300' : 'bg-gray-100 border-gray-300 text-gray-700'
            }`}
          >
            {showLineNumbers ? 'Hide' : 'Show'} Lines
          </button>
          <button
            onClick={() => downloadContent(analysis?.raw_llm_output || '', 'raw-llm-output.txt')}
            className={`px-3 py-1 text-xs font-medium rounded border flex items-center gap-1 ${
              darkMode ? 'bg-zinc-800 border-zinc-700 text-zinc-300' : 'bg-gray-100 border-gray-300 text-gray-700'
            }`}
          >
            <ArrowDownTrayIcon className="h-3 w-3" />
            Export
          </button>
        </div>
      </div>

      {/* Search and Filter Controls */}
      <div className="mb-4 space-y-3">
        <div className="flex items-center space-x-2">
          <div className="relative flex-1">
            <MagnifyingGlassIcon className="h-4 w-4 absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              placeholder="Search in raw output..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className={`w-full pl-10 pr-4 py-2 text-sm border rounded-lg ${
                darkMode ? 'bg-zinc-800 border-zinc-700 text-white placeholder-gray-400' : 'bg-white border-gray-300 text-gray-900 placeholder-gray-500'
              }`}
            />
          </div>
          <div className="flex items-center space-x-1">
            <FunnelIcon className="h-4 w-4 text-gray-400" />
            <select
              value={selectedFramework}
              onChange={(e) => setSelectedFramework(e.target.value)}
              className={`px-3 py-2 text-sm border rounded-lg ${
                darkMode ? 'bg-zinc-800 border-zinc-700 text-white' : 'bg-white border-gray-300 text-gray-900'
              }`}
            >
              <option value="all">All Frameworks</option>
              <option value="owasp">OWASP</option>
              <option value="mitre">MITRE</option>
              <option value="nist">NIST</option>
              <option value="cis">CIS</option>
              <option value="risk">Risk Analysis</option>
              <option value="architecture">Architecture</option>
              <option value="general">General</option>
            </select>
          </div>
        </div>

        {searchTerm && (
          <div className="flex items-center justify-between">
            <p className="text-sm text-gray-500 dark:text-gray-400">
              Found {filteredSections.length} section{filteredSections.length !== 1 ? 's' : ''} matching "{searchTerm}"
            </p>
            <button
              onClick={() => setSearchTerm('')}
              className="text-sm text-gray-500 hover:text-gray-700 dark:hover:text-gray-300"
            >
              <XMarkIcon className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>

      {/* Parsed Sections */}
      {parsedSections.length > 0 ? (
        <div className="space-y-4">
          {filteredSections.map((section) => (
            <div key={section.title} className={`border rounded-lg ${darkMode ? 'bg-zinc-800 border-zinc-700' : 'bg-gray-50 border-gray-200'}`}>
              <div 
                className="p-4 cursor-pointer hover:bg-gray-100 dark:hover:bg-zinc-700 transition-colors"
                onClick={() => toggleSection(section.title)}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-3">
                    {expandedSections.has(section.title) ? 
                      <ChevronDownIcon className="h-5 w-5 text-gray-500" /> : 
                      <ChevronRightIcon className="h-5 w-5 text-gray-500" />
                    }
                    {getFrameworkIcon(section.type)}
                    <h3 className="font-medium text-gray-900 dark:text-white">
                      {section.title}
                    </h3>
                    {section.count && (
                      <span className={`px-2 py-1 text-xs font-medium rounded ${getFrameworkColor(section.type)}`}>
                        {section.count} items
                      </span>
                    )}
                  </div>
                  <div className="flex items-center space-x-2">
                    <button
                      onClick={(e) => {
                        e.stopPropagation()
                        copyToClipboard(section.content)
                      }}
                      className={`p-1 rounded hover:bg-gray-200 dark:hover:bg-zinc-600 ${
                        darkMode ? 'text-gray-400' : 'text-gray-600'
                      }`}
                    >
                      <ClipboardDocumentIcon className="h-4 w-4" />
                    </button>
                    <button
                      onClick={(e) => {
                        e.stopPropagation()
                        downloadContent(section.content, `${section.title.toLowerCase().replace(/\s+/g, '-')}.txt`)
                      }}
                      className={`p-1 rounded hover:bg-gray-200 dark:hover:bg-zinc-600 ${
                        darkMode ? 'text-gray-400' : 'text-gray-600'
                      }`}
                    >
                      <ArrowDownTrayIcon className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </div>

              {expandedSections.has(section.title) && (
                <div className="border-t border-gray-200 dark:border-zinc-700 p-4">
                  <div className="max-h-96 overflow-y-auto">
                    {renderContentWithLineNumbers(section.content)}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      ) : (
        <div className={`text-center py-8 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
          <DocumentTextIcon className="h-12 w-12 mx-auto mb-4" />
          <p className="text-lg font-medium">No Raw Output Available</p>
          <p className="text-sm mt-2">Raw LLM output is not available for this analysis.</p>
        </div>
      )}

      {/* Context Information */}
      <div className={`mt-6 p-4 rounded-lg ${darkMode ? 'bg-zinc-800' : 'bg-blue-50'}`}>
        <div className="flex items-start space-x-2">
          <InformationCircleIcon className="h-4 w-4 text-blue-500 mt-0.5" />
          <div className="text-sm">
            <p className={`font-medium ${darkMode ? 'text-blue-400' : 'text-blue-800'}`}>About Raw Output</p>
            <p className={`mt-1 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
              This is the complete, unprocessed output from the LLM analysis. It contains structured data from multiple security frameworks 
              (OWASP 2025, MITRE ATT&CK, NIST CSF, CIS Controls) along with risk assessments and architecture insights. 
              Use the search and filter options to explore specific sections.
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
