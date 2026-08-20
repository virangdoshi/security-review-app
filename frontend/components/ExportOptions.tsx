'use client'

import { useState } from 'react'
import {
  DocumentArrowDownIcon,
  CheckCircleIcon,
  ExclamationTriangleIcon,
  CogIcon,
} from '@heroicons/react/24/outline'
import { Analysis } from '@/types'
import { apiClient } from '@/lib/apiClient'

interface ExportOptionsProps {
  analysis: Analysis
  onExportComplete?: (downloadUrl: string) => void
}

interface ExportRequest {
  analysis_id: string
  format: 'pdf' | 'docx'
  audience: 'executive' | 'technical' | 'security' | 'compliance'
  include_sections: string[]
  custom_options?: Record<string, any>
}

export default function ExportOptions({ analysis, onExportComplete }: ExportOptionsProps) {
  const [isExporting, setIsExporting] = useState(false)
  const [exportStatus, setExportStatus] = useState<'idle' | 'success' | 'error'>('idle')
  const [exportMessage, setExportMessage] = useState('')
  const [selectedFormat, setSelectedFormat] = useState<'pdf' | 'docx'>('pdf')
  const [selectedAudience, setSelectedAudience] = useState<
    'executive' | 'technical' | 'security' | 'compliance'
  >('executive')
  const [selectedSections, setSelectedSections] = useState({
    summary: true,
    findings: true,
    threats: true,
    components: true,
    recommendations: true,
  })

  const handleExport = async () => {
    setIsExporting(true)
    setExportStatus('idle')
    setExportMessage('')

    try {
      const exportRequest: ExportRequest = {
        analysis_id: analysis.analysis_id,
        format: selectedFormat,
        audience: selectedAudience,
        include_sections: (
          Object.keys(selectedSections) as Array<keyof typeof selectedSections>
        )
          .filter((section) => selectedSections[section])
          .map((section) => section),
      }

      const response = await apiClient('/api/export/export', {
        method: 'POST',
        body: JSON.stringify(exportRequest),
      })

      if (!response.ok) {
        throw new Error(`Export failed: ${response.statusText}`)
      }

      const result = await response.json()

      setExportStatus('success')
      setExportMessage(result.message)

      if (result.download_url) {
        const downloadPath = String(result.download_url)
        const downloadResponse = await apiClient(downloadPath)
        if (!downloadResponse.ok) {
          throw new Error(`Download failed: ${downloadResponse.statusText}`)
        }
        const blob = await downloadResponse.blob()
        const objectUrl = URL.createObjectURL(blob)

        if (typeof window !== 'undefined' && typeof document !== 'undefined') {
          const link = document.createElement('a')
          link.href = objectUrl
          link.download = `security_analysis_${analysis.analysis_id}.${selectedFormat}`
          document.body.appendChild(link)
          link.click()
          document.body.removeChild(link)
          URL.revokeObjectURL(objectUrl)

          if (onExportComplete) {
            onExportComplete(downloadPath)
          }
        }
      }
    } catch (error) {
      setExportStatus('error')
      setExportMessage(error instanceof Error ? error.message : 'Export failed')
    } finally {
      setIsExporting(false)
    }
  }

  const toggleSection = (section: keyof typeof selectedSections) => {
    setSelectedSections((prev) => ({
      ...prev,
      [section]: !prev[section],
    }))
  }

  const getAudienceDescription = (audience: string) => {
    switch (audience) {
      case 'executive':
        return 'High-level summary for leadership and decision makers.'
      case 'technical':
        return 'Detailed technical information for developers and engineers.'
      case 'security':
        return 'Comprehensive security analysis for security teams.'
      case 'compliance':
        return 'Compliance-focused report for auditors and compliance officers.'
      default:
        return ''
    }
  }

  return (
    <div className="panel max-w-2xl mx-auto">
      <div className="panel-header">
        <span className="flex items-center gap-2">
          <DocumentArrowDownIcon
            className="w-4 h-4"
            style={{ color: 'rgb(var(--accent))' }}
          />
          Export security analysis
        </span>
      </div>
      <div className="p-4 space-y-4">
        <p className="text-xs text-fg-muted">
          Customize and export your security analysis report for different audiences.
        </p>

        {exportStatus !== 'idle' && (
          <div
            className="panel p-3 text-xs flex items-center gap-2"
            style={
              exportStatus === 'success'
                ? {
                    borderColor: 'rgb(var(--ok) / 0.4)',
                    background: 'rgb(var(--ok) / 0.05)',
                    color: 'rgb(var(--ok))',
                  }
                : {
                    borderColor: 'rgb(var(--bad) / 0.4)',
                    background: 'rgb(var(--bad) / 0.05)',
                    color: 'rgb(var(--bad))',
                  }
            }
          >
            {exportStatus === 'success' ? (
              <CheckCircleIcon className="h-4 w-4 flex-shrink-0" />
            ) : (
              <ExclamationTriangleIcon className="h-4 w-4 flex-shrink-0" />
            )}
            <span>{exportMessage}</span>
          </div>
        )}

        <div>
          <label className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
            Export format
          </label>
          <div className="grid grid-cols-2 gap-2 mt-1.5">
            {(['pdf', 'docx'] as const).map((fmt) => {
              const active = selectedFormat === fmt
              return (
                <button
                  key={fmt}
                  onClick={() => setSelectedFormat(fmt)}
                  className={`panel p-3 text-center transition-colors hover:bg-panel-2 ${
                    active ? 'ring-1 ring-accent border-accent' : ''
                  }`}
                >
                  <DocumentArrowDownIcon
                    className="h-5 w-5 mx-auto mb-1"
                    style={{
                      color: active
                        ? 'rgb(var(--accent))'
                        : 'rgb(var(--fg-subtle))',
                    }}
                  />
                  <div className="text-sm font-medium text-fg">
                    {fmt === 'pdf' ? 'PDF' : 'Word document'}
                  </div>
                  <div className="text-2xs text-fg-subtle mt-0.5">
                    {fmt === 'pdf'
                      ? 'Best for sharing and printing'
                      : 'Editable format'}
                  </div>
                </button>
              )
            })}
          </div>
        </div>

        <div>
          <label className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
            Target audience
          </label>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 mt-1.5">
            {(['executive', 'technical', 'security', 'compliance'] as const).map(
              (audience) => {
                const active = selectedAudience === audience
                return (
                  <button
                    key={audience}
                    onClick={() => setSelectedAudience(audience)}
                    className={`panel p-3 text-left transition-colors hover:bg-panel-2 ${
                      active ? 'ring-1 ring-accent border-accent' : ''
                    }`}
                  >
                    <div className="text-sm font-medium capitalize text-fg">
                      {audience}
                    </div>
                    <div className="text-2xs text-fg-subtle mt-0.5">
                      {getAudienceDescription(audience)}
                    </div>
                  </button>
                )
              }
            )}
          </div>
        </div>

        <div>
          <label className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
            Include sections
          </label>
          <div className="space-y-1 mt-1.5">
            {Object.entries({
              summary: 'Executive summary',
              findings: 'Security findings',
              threats: 'Threat analysis',
              components: 'System components',
              recommendations: 'Recommendations',
            }).map(([key, label]) => (
              <label
                key={key}
                className="flex items-center gap-2 cursor-pointer p-1.5 rounded hover:bg-panel-2"
              >
                <input
                  type="checkbox"
                  checked={
                    selectedSections[key as keyof typeof selectedSections]
                  }
                  onChange={() =>
                    toggleSection(key as keyof typeof selectedSections)
                  }
                  className="h-3.5 w-3.5 rounded border-border"
                  style={{ accentColor: 'rgb(var(--accent))' }}
                />
                <span className="text-xs text-fg">{label}</span>
              </label>
            ))}
          </div>
        </div>

        <div className="flex justify-end pt-2 border-t border-border">
          <button
            onClick={handleExport}
            disabled={
              isExporting ||
              Object.values(selectedSections).every((included) => !included)
            }
            className="btn btn-primary disabled:opacity-50"
          >
            {isExporting ? (
              <>
                <CogIcon className="h-3.5 w-3.5 animate-spin" />
                Generating…
              </>
            ) : (
              <>
                <DocumentArrowDownIcon className="h-3.5 w-3.5" />
                Export {selectedFormat.toUpperCase()}
              </>
            )}
          </button>
        </div>

        <div className="panel p-3 bg-panel-2">
          <h4 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
            Analysis summary
          </h4>
          <ul className="text-xs text-fg-muted space-y-0.5">
            <li>
              <span className="font-mono tabular-nums text-fg">
                {analysis.findings.length}
              </span>{' '}
              security findings identified
            </li>
            <li>
              <span className="font-mono tabular-nums text-fg">
                {analysis.threats.length}
              </span>{' '}
              potential threats analyzed
            </li>
            <li>
              <span className="font-mono tabular-nums text-fg">
                {analysis.components.length}
              </span>{' '}
              system components reviewed
            </li>
            <li>
              Confidence score:{' '}
              <span className="font-mono tabular-nums text-fg">
                {(analysis.confidence_score * 100).toFixed(1)}%
              </span>
            </li>
          </ul>
        </div>
      </div>
    </div>
  )
}
