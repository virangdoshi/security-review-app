'use client'

import { useEffect, useState } from 'react'
import { 
  BuildingOfficeIcon, 
  CheckCircleIcon,
  ExclamationTriangleIcon,
  DocumentTextIcon
} from '@heroicons/react/24/outline'
import { Analysis } from '@/types'

interface ConfluenceSaveOptionsProps {
  analysis: Analysis
  onSaveComplete?: (pageUrl: string) => void
}

interface ConfluenceSpace {
  key: string
  name: string
  type: string
  description: string
  status: string
}

export default function ConfluenceSaveOptions({ analysis, onSaveComplete }: ConfluenceSaveOptionsProps) {
  const [isSaving, setIsSaving] = useState(false)
  const [saveStatus, setSaveStatus] = useState<'idle' | 'success' | 'error'>('idle')
  const [saveMessage, setSaveMessage] = useState('')
  const [spaces, setSpaces] = useState<ConfluenceSpace[]>([])
  const [selectedSpace, setSelectedSpace] = useState('')
  const [pageTitle, setPageTitle] = useState(`Security Analysis - ${analysis.analysis_id}`)
  const [parentPageId, setParentPageId] = useState('')
  const [selectedSections, setSelectedSections] = useState({
    summary: true,
    findings: true,
    threats: true,
    components: true,
    recommendations: true
  })
  const [customNotes, setCustomNotes] = useState('')

  const loadSpaces = async () => {
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/integrations/confluence-spaces`)
      if (response.ok) {
        const data = await response.json()
        setSpaces(data.spaces || [])
      }
    } catch (error) {
      console.error('Failed to load Confluence spaces:', error)
      setSpaces([])
    }
  }

  const handleSave = async () => {
    if (!selectedSpace) {
      setSaveStatus('error')
      setSaveMessage('Please select a Confluence space')
      return
    }

    setIsSaving(true)
    setSaveStatus('idle')
    setSaveMessage('')

    try {
      const saveRequest = {
        analysis_id: analysis.analysis_id,
        space_key: selectedSpace,
        page_title: pageTitle,
        parent_page_id: parentPageId || undefined,
        include_sections: Object.entries(selectedSections)
          .filter(([_, included]) => included)
          .map(([section]) => section),
        custom_content: customNotes || undefined
      }

      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/integrations/save-to-confluence`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(saveRequest),
      })

      if (!response.ok) {
        throw new Error(`Save failed: ${response.statusText}`)
      }

      const result = await response.json()
      
      setSaveStatus('success')
      setSaveMessage(result.message)
      
      if (result.page_url && onSaveComplete) {
        onSaveComplete(result.page_url)
      }
    } catch (error) {
      setSaveStatus('error')
      setSaveMessage(error instanceof Error ? error.message : 'Save failed')
    } finally {
      setIsSaving(false)
    }
  }

  const toggleSection = (section: keyof typeof selectedSections) => {
    setSelectedSections(prev => ({
      ...prev,
      [section]: !prev[section]
    }))
  }

  // Load spaces on component mount
  useEffect(() => {
    loadSpaces()
  }, [])

  return (
    <div className="max-w-2xl mx-auto">
      <div className="text-left mb-8">
        <h3 className="text-xl font-bold text-gray-900 mb-2">Save to Confluence</h3>
        <p className="text-gray-600">
          Save your security analysis to a Confluence page for team collaboration.
        </p>
      </div>

      {/* Save Status */}
      {saveStatus !== 'idle' && (
        <div className={`mb-6 rounded-lg p-4 ${
          saveStatus === 'success' 
            ? 'bg-green-50 border border-green-200' 
            : 'bg-red-50 border border-red-200'
        }`}>
          <div className="flex items-center">
            {saveStatus === 'success' ? (
              <CheckCircleIcon className="h-5 w-5 text-green-400 mr-2" />
            ) : (
              <ExclamationTriangleIcon className="h-5 w-5 text-red-400 mr-2" />
            )}
            <span className={`text-sm ${
              saveStatus === 'success' ? 'text-green-800' : 'text-red-800'
            }`}>
              {saveMessage}
            </span>
          </div>
        </div>
      )}

      {/* Space Selection */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Confluence Space
        </label>
        <select
          value={selectedSpace}
          onChange={(e) => setSelectedSpace(e.target.value)}
          className="input w-full"
        >
          <option value="">Select a space...</option>
          {spaces.map((space) => (
            <option key={space.key} value={space.key}>
              {space.name} ({space.key})
            </option>
          ))}
        </select>
        {spaces.length === 0 && (
          <p className="text-sm text-gray-500 mt-1">
            No Confluence spaces available. Please configure the integration first.
          </p>
        )}
      </div>

      {/* Page Title */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Page Title
        </label>
        <input
          type="text"
          value={pageTitle}
          onChange={(e) => setPageTitle(e.target.value)}
          className="input w-full"
          placeholder="Enter page title..."
        />
      </div>

      {/* Parent Page ID (Optional) */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Parent Page ID (Optional)
        </label>
        <input
          type="text"
          value={parentPageId}
          onChange={(e) => setParentPageId(e.target.value)}
          className="input w-full"
          placeholder="Enter parent page ID to create as child page..."
        />
        <p className="text-sm text-gray-500 mt-1">
          Leave empty to create as a top-level page
        </p>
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

      {/* Custom Notes */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Additional Notes (Optional)
        </label>
        <textarea
          value={customNotes}
          onChange={(e) => setCustomNotes(e.target.value)}
          rows={3}
          className="input w-full"
          placeholder="Add any additional notes or context..."
        />
      </div>

      {/* Save Button */}
      <div className="flex justify-center">
        <button
          onClick={handleSave}
          disabled={isSaving || !selectedSpace || Object.values(selectedSections).every(included => !included)}
          className="btn btn-primary flex items-center"
        >
          {isSaving ? (
            <>
              <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white mr-2"></div>
              Saving to Confluence...
            </>
          ) : (
            <>
              <BuildingOfficeIcon className="h-4 w-4 mr-2" />
              Save to Confluence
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

      {/* Confluence Info */}
      <div className="mt-6 p-4 bg-blue-50 rounded-lg">
        <div className="flex items-start">
          <BuildingOfficeIcon className="h-5 w-5 text-blue-400 mr-2 mt-0.5" />
          <div>
            <h4 className="text-sm font-medium text-blue-900 mb-1">About Confluence Integration</h4>
            <p className="text-sm text-blue-700">
              This will create a new page in your selected Confluence space with the security analysis results. 
              The page will include formatted content with tables, proper headings, and all selected sections.
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
