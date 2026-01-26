'use client'

import { useState } from 'react'
import { 
  DocumentArrowDownIcon, 
  CheckCircleIcon,
  ExclamationTriangleIcon,
  CogIcon
} from '@heroicons/react/24/outline'
import { Analysis } from '@/types'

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
  const [selectedAudience, setSelectedAudience] = useState<'executive' | 'technical' | 'security' | 'compliance'>('executive')
  const [selectedSections, setSelectedSections] = useState({
    summary: true,
    findings: true,
    threats: true,
    components: true,
    recommendations: true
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
        include_sections: (Object.keys(selectedSections) as Array<keyof typeof selectedSections>)
          .filter(section => selectedSections[section])
          .map(section => section)
      }

      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/analysis/export`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(exportRequest),
      })

      if (!response.ok) {
        throw new Error(`Export failed: ${response.statusText}`)
      }

      const result = await response.json()
      
      setExportStatus('success')
      setExportMessage(result.message)
      
      // Trigger download
      if (result.download_url) {
        const apiBaseUrl = process.env.NEXT_PUBLIC_API_URL
        const downloadUrl =
          typeof result.download_url === 'string' && result.download_url.startsWith('/')
            ? `${apiBaseUrl}${result.download_url}`
            : result.download_url

        if (typeof window !== 'undefined' && typeof document !== 'undefined') {
          const link = document.createElement('a')
          link.href = downloadUrl
          link.download = `security_analysis_${analysis.analysis_id}.${selectedFormat}`
          document.body.appendChild(link)
          link.click()
          document.body.removeChild(link)
          
          if (onExportComplete) {
            onExportComplete(downloadUrl)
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
    setSelectedSections(prev => ({
      ...prev,
      [section]: !prev[section]
    }))
  }

  const getAudienceDescription = (audience: string) => {
    switch (audience) {
      case 'executive':
        return 'High-level summary for leadership and decision makers'
      case 'technical':
        return 'Detailed technical information for developers and engineers'
      case 'security':
        return 'Comprehensive security analysis for security teams'
      case 'compliance':
        return 'Compliance-focused report for auditors and compliance officers'
      default:
        return ''
    }
  }

  return (
    <div className="max-w-2xl mx-auto">
      <div className="text-left mb-8">
        <h3 className="text-xl font-bold text-gray-900 mb-2">Export Security Analysis</h3>
        <p className="text-gray-600">
          Customize and export your security analysis report for different audiences.
        </p>
      </div>

      {/* Export Status */}
      {exportStatus !== 'idle' && (
        <div className={`mb-6 rounded-lg p-4 ${
          exportStatus === 'success' 
            ? 'bg-green-50 border border-green-200' 
            : 'bg-red-50 border border-red-200'
        }`}>
          <div className="flex items-center">
            {exportStatus === 'success' ? (
              <CheckCircleIcon className="h-5 w-5 text-green-400 mr-2" />
            ) : (
              <ExclamationTriangleIcon className="h-5 w-5 text-red-400 mr-2" />
            )}
            <span className={`text-sm ${
              exportStatus === 'success' ? 'text-green-800' : 'text-red-800'
            }`}>
              {exportMessage}
            </span>
          </div>
        </div>
      )}

      {/* Format Selection */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Export Format
        </label>
        <div className="grid grid-cols-2 gap-3">
          <button
            onClick={() => setSelectedFormat('pdf')}
            className={`p-3 border rounded-lg transition-colors ${
              selectedFormat === 'pdf'
                ? 'border-primary-500 bg-primary-50 text-primary-700'
                : 'border-gray-300 hover:border-gray-400'
            }`}
          >
            <DocumentArrowDownIcon className="h-6 w-6 mx-auto mb-1" />
            <div className="text-sm font-medium">PDF</div>
            <div className="text-xs text-gray-500">Best for sharing and printing</div>
          </button>
          <button
            onClick={() => setSelectedFormat('docx')}
            className={`p-3 border rounded-lg transition-colors ${
              selectedFormat === 'docx'
                ? 'border-primary-500 bg-primary-50 text-primary-700'
                : 'border-gray-300 hover:border-gray-400'
            }`}
          >
            <DocumentArrowDownIcon className="h-6 w-6 mx-auto mb-1" />
            <div className="text-sm font-medium">Word Document</div>
            <div className="text-xs text-gray-500">Editable format</div>
          </button>
        </div>
      </div>

      {/* Audience Selection */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Target Audience
        </label>
        <div className="grid grid-cols-2 gap-3">
          {(['executive', 'technical', 'security', 'compliance'] as const).map((audience) => (
            <button
              key={audience}
              onClick={() => setSelectedAudience(audience)}
              className={`p-3 border rounded-lg transition-colors text-left ${
                selectedAudience === audience
                  ? 'border-primary-500 bg-primary-50 text-primary-700'
                  : 'border-gray-300 hover:border-gray-400'
              }`}
            >
              <div className="text-sm font-medium capitalize">{audience}</div>
              <div className="text-xs text-gray-500 mt-1">
                {getAudienceDescription(audience)}
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Sections Selection */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Include Sections
        </label>
        <div className="space-y-2">
          {Object.entries({
            summary: 'Executive Summary',
            findings: 'Security Findings',
            threats: 'Threat Analysis',
            components: 'System Components',
            recommendations: 'Recommendations'
          }).map(([key, label]) => (
            <label key={key} className="flex items-center cursor-pointer">
              <input
                type="checkbox"
                checked={selectedSections[key as keyof typeof selectedSections]}
                onChange={() => toggleSection(key as keyof typeof selectedSections)}
                className="h-4 w-4 text-primary-600 focus:ring-primary-500 border-gray-300 rounded mr-3"
              />
              <span className="text-sm text-gray-700">{label}</span>
            </label>
          ))}
        </div>
      </div>

      {/* Export Button */}
      <div className="flex justify-center">
        <button
          onClick={handleExport}
          disabled={isExporting || Object.values(selectedSections).every(included => !included)}
          className="btn btn-primary flex items-center"
        >
          {isExporting ? (
            <>
              <CogIcon className="h-4 w-4 mr-2 animate-spin" />
              Generating Report...
            </>
          ) : (
            <>
              <DocumentArrowDownIcon className="h-4 w-4 mr-2" />
              Export {selectedFormat.toUpperCase()}
            </>
          )}
        </button>
      </div>

      {/* Analysis Summary */}
      <div className="mt-8 p-4 bg-gray-50 rounded-lg">
        <h4 className="text-sm font-medium text-gray-700 mb-2">Analysis Summary</h4>
        <div className="text-xs text-gray-600 space-y-1">
          <div>• {analysis.findings.length} security findings identified</div>
          <div>• {analysis.threats.length} potential threats analyzed</div>
          <div>• {analysis.components.length} system components reviewed</div>
          <div>• Confidence score: {(analysis.confidence_score * 100).toFixed(1)}%</div>
        </div>
      </div>
    </div>
  )
}
