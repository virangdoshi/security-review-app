'use client'

import { useState } from 'react'
import { Analysis, Finding } from '@/types'
import { formatToLocalDate } from '../lib/dateUtils';
import DocumentOverview from './DocumentOverview'
import FindingCard from './FindingCard'
import PolicyContext from './PolicyContext'
import Link from 'next/link'
import { 
  ArrowDownTrayIcon, 
  ChatBubbleLeftRightIcon,
  FunnelIcon,
  BarsArrowDownIcon
} from '@heroicons/react/24/outline'

interface SecurityDashboardProps {
  analysis: Analysis
  onAnalysisCompleted?: (analysis: Analysis) => void
}

export default function SecurityDashboard({ analysis }: SecurityDashboardProps) {
  const [selectedFinding, setSelectedFinding] = useState<Finding | null>(null)
  const [filter, setFilter] = useState<'all' | 'critical' | 'high' | 'medium' | 'low'>('all')
  const [sortBy, setSortBy] = useState<'severity' | 'priority' | 'component'>('severity')

  const filteredFindings = analysis.findings
    .filter(finding => filter === 'all' || finding.severity === filter)
    .sort((a, b) => {
      if (sortBy === 'severity') {
        const severityOrder: Record<string, number> = { critical: 4, high: 3, medium: 2, low: 1 }
        return (severityOrder[b.severity] || 0) - (severityOrder[a.severity] || 0)
      }
      if (sortBy === 'priority') {
        const priorityOrder: Record<string, number> = { P0: 3, P1: 2, P2: 1, P3: 0 }
        return (priorityOrder[b.priority] || 0) - (priorityOrder[a.priority] || 0)
      }
      return (a.component || '').localeCompare(b.component || '')
    })

  const handleExportReport = () => {
    // Generate markdown report
    const report = generateMarkdownReport(analysis)
    
    // Create and download file
    const blob = new Blob([report], { type: 'text/markdown' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `security-analysis-${analysis.analysis_id.slice(-8)}.md`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  const handleCreateJiraTicket = () => {
    // Generate Jira ticket content
    const criticalFindings = analysis.findings.filter(f => f.severity === 'critical' || f.severity === 'high')
    const ticketContent = generateJiraTicketContent(analysis, criticalFindings)
    
    // Copy to clipboard for now (in real implementation, this would integrate with Jira API)
    navigator.clipboard.writeText(ticketContent).then(() => {
      alert('Jira ticket content copied to clipboard!')
    })
  }

  const generateMarkdownReport = (analysis: Analysis): string => {
    let report = `# Security Analysis Report\n\n`
    report += `**Analysis ID:** ${analysis.analysis_id}\n`
    report += `**Date:** ${formatToLocalDate(analysis.timestamp)}\n`
    report += `**Confidence Score:** ${(analysis.confidence_score * 100).toFixed(0)}%\n\n`

    report += `## Executive Summary\n\n${analysis.summary}\n\n`

    report += `## Components (${analysis.components.length})\n\n`
    analysis.components.forEach((component, index) => {
      report += `${index + 1}. **${component.name}** (${component.type})\n`
      if (component.description) report += `   - ${component.description}\n`
      if (component.trust_boundary) report += `   - Trust Boundary: ${component.trust_boundary}\n`
      report += `\n`
    })

    report += `## Security Findings (${analysis.findings.length})\n\n`
    const criticalFindings = analysis.findings.filter(f => f.severity === 'critical')
    const highFindings = analysis.findings.filter(f => f.severity === 'high')
    const mediumFindings = analysis.findings.filter(f => f.severity === 'medium')
    const lowFindings = analysis.findings.filter(f => f.severity === 'low')

    if (criticalFindings.length > 0) {
      report += `### Critical Issues (${criticalFindings.length})\n\n`
      criticalFindings.forEach((finding, index) => {
        report += `#### ${index + 1}. ${finding.title}\n`
        report += `**Priority:** ${finding.priority}\n`
        report += `**Component:** ${finding.component || 'N/A'}\n\n`
        report += `${finding.description}\n\n`
        if (finding.recommendation) {
          report += `**Recommendation:** ${finding.recommendation}\n\n`
        }
        if (finding.citation_url) {
          report += `**Reference:** [View Policy](${finding.citation_url})\n\n`
        }
        report += `---\n\n`
      })
    }

    if (highFindings.length > 0) {
      report += `### High Priority Issues (${highFindings.length})\n\n`
      highFindings.forEach((finding, index) => {
        report += `#### ${index + 1}. ${finding.title}\n`
        report += `**Priority:** ${finding.priority}\n`
        report += `**Component:** ${finding.component || 'N/A'}\n\n`
        report += `${finding.description}\n\n`
        if (finding.recommendation) {
          report += `**Recommendation:** ${finding.recommendation}\n\n`
        }
        if (finding.citation_url) {
          report += `**Reference:** [View Policy](${finding.citation_url})\n\n`
        }
        report += `---\n\n`
      })
    }

    report += `## Threat Analysis\n\n`
    analysis.threats.forEach((threat, index) => {
      report += `### ${index + 1}. ${threat.category}\n`
      report += `**Likelihood:** ${threat.likelihood}\n`
      report += `**Impact:** ${threat.impact}\n\n`
      report += `${threat.description}\n\n`
      if (threat.mitigation) {
        report += `**Mitigation:** ${threat.mitigation}\n\n`
      }
      report += `---\n\n`
    })

    return report
  }

  const generateJiraTicketContent = (analysis: Analysis, criticalFindings: Finding[]): string => {
    const documentTitle = (analysis as any).document_title || 'Security Review Document'
    let content = `${documentTitle}\n\n`
    content += `h2. Security Analysis Summary\n\n`
    content += `A security analysis has identified ${criticalFindings.length} critical/high priority issues that require immediate attention.\n\n`
    
    content += `*Analysis Confidence: ${(analysis.confidence_score * 100).toFixed(0)}%*\n\n`

    content += `h2. Critical Issues\n\n`
    criticalFindings.forEach((finding, index) => {
      content += `h3. ${index + 1}. ${finding.title}\n\n`
      content += `{panel:title=Priority ${finding.priority}|borderStyle=solid|borderColor=#cc0000}\n`
      content += `${finding.description}\n\n`
      if (finding.recommendation) {
        content += `*Recommendation:* ${finding.recommendation}\n\n`
      }
      content += `{panel}\n\n`
    })

    content += `h2. Required Actions\n\n`
    content += `# [ ] Review and address all critical findings\n`
    content += `# [ ] Update design documentation\n`
    content += `# [ ] Schedule follow-up security review\n`
    content += `# [ ] Implement security controls\n\n`

    content += `h2. Additional Information\n\n`
    content += `* Total Components: ${analysis.components.length}\n`
    content += `* Total Findings: ${analysis.findings.length}\n`
    content += `* Analysis Date: ${formatToLocalDate(analysis.timestamp)}\n`

    return content
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header with Actions */}
      <div className="bg-white border-b border-gray-200 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div>
              <h1 className="text-xl font-semibold text-gray-900">Security Analysis Results</h1>
              <p className="text-sm text-gray-500">
                {analysis.components.length} components • {analysis.findings.length} findings • {(analysis.confidence_score * 100).toFixed(0)}% confidence
              </p>
            </div>
            
            <div className="flex items-center space-x-3">
              <button
                onClick={handleExportReport}
                className="btn btn-secondary btn-sm flex items-center"
              >
                <ArrowDownTrayIcon className="h-4 w-4 mr-2" />
                Export Report
              </button>
              <button
                onClick={handleCreateJiraTicket}
                className="btn btn-primary btn-sm"
              >
                Create Jira Ticket
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Main Dashboard Layout */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          
          {/* Left Column - Document Overview */}
          <div className="lg:col-span-3">
            <DocumentOverview 
              analysis={analysis}
              onFindingSelect={setSelectedFinding}
            />
          </div>

          {/* Center Column - Findings Feed */}
          <div className="lg:col-span-6">
            <div className="bg-white rounded-lg shadow-sm border border-gray-200">
              {/* Findings Header */}
              <div className="px-6 py-4 border-b border-gray-200">
                <div className="flex items-center justify-between">
                  <h2 className="text-lg font-medium text-gray-900">Security Findings</h2>
                  <div className="flex items-center space-x-2">
                    {/* Filter */}
                    <div className="relative">
                      <select
                        value={filter}
                        onChange={(e) => setFilter(e.target.value as any)}
                        className="appearance-none bg-white border border-gray-300 rounded-md py-1.5 pl-8 pr-6 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                      >
                        <option value="all">All Severities</option>
                        <option value="critical">Critical</option>
                        <option value="high">High</option>
                        <option value="medium">Medium</option>
                        <option value="low">Low</option>
                      </select>
                      <FunnelIcon className="h-4 w-4 text-gray-400 absolute left-2 top-2" />
                    </div>
                    
                    {/* Sort */}
                    <div className="relative">
                      <select
                        value={sortBy}
                        onChange={(e) => setSortBy(e.target.value as any)}
                        className="appearance-none bg-white border border-gray-300 rounded-md py-1.5 pl-8 pr-6 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                      >
                        <option value="severity">Sort by Severity</option>
                        <option value="priority">Sort by Priority</option>
                        <option value="component">Sort by Component</option>
                      </select>
                      <BarsArrowDownIcon className="h-4 w-4 text-gray-400 absolute left-2 top-2" />
                    </div>
                  </div>
                </div>
              </div>

              {/* Findings List */}
              <div className="max-h-[600px] overflow-y-auto">
                {filteredFindings.length === 0 ? (
                  <div className="p-6 text-center text-gray-500">
                    No findings match the current filter.
                  </div>
                ) : (
                  <div className="divide-y divide-gray-200">
                    {filteredFindings.map((finding) => (
                      <FindingCard
                        key={finding.id}
                        finding={finding}
                        isSelected={selectedFinding?.id === finding.id}
                        onSelect={() => setSelectedFinding(finding)}
                      />
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Right Column - Policy Context */}
          <div className="lg:col-span-3">
            <PolicyContext 
              finding={selectedFinding}
              analysis={analysis}
            />
          </div>
        </div>

        {/* Primary assistant: StackAI (avoids duplicating in-app chat on this page) */}
        <div className="mt-6 rounded-xl border border-primary-200 bg-primary-50/80 p-6 dark:border-primary-800 dark:bg-primary-950/40">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3">
              <ChatBubbleLeftRightIcon className="h-8 w-8 shrink-0 text-primary-600 dark:text-primary-400" />
              <div>
                <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
                  Continue with the AI assistant
                </h3>
                <p className="mt-1 text-sm text-gray-600 dark:text-gray-400">
                  Follow-up questions are handled by our primary StackAI assistant. For optional chat grounded in{' '}
                  <span className="font-medium">this review&apos;s</span> findings, use{' '}
                  <Link href="/chat" className="font-medium text-primary-600 underline hover:text-primary-700 dark:text-primary-400">
                    In-app chat
                  </Link>
                  .
                </p>
              </div>
            </div>
            <Link
              href="/managed-chat"
              className="inline-flex shrink-0 items-center justify-center rounded-lg bg-primary-600 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-primary-700 dark:bg-primary-500 dark:hover:bg-primary-600"
            >
              Open AI assistant
            </Link>
          </div>
        </div>
      </div>
    </div>
  )
}
