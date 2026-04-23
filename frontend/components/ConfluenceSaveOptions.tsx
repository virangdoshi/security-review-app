'use client'

import { useEffect, useState } from 'react'
import {
  BuildingOfficeIcon,
  CheckCircleIcon,
  ExclamationTriangleIcon,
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

export default function ConfluenceSaveOptions({
  analysis,
  onSaveComplete,
}: ConfluenceSaveOptionsProps) {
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
    recommendations: true,
  })
  const [customNotes, setCustomNotes] = useState('')

  const loadSpaces = async () => {
    try {
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/confluence/confluence-spaces`
      )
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
      setSaveMessage('Please select a Confluence space.')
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
        custom_content: customNotes || undefined,
      }

      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/confluence/save-to-confluence`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(saveRequest),
        }
      )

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
    setSelectedSections((prev) => ({
      ...prev,
      [section]: !prev[section],
    }))
  }

  useEffect(() => {
    loadSpaces()
  }, [])

  return (
    <div className="panel max-w-2xl mx-auto">
      <div className="panel-header">
        <span className="flex items-center gap-2">
          <BuildingOfficeIcon
            className="w-4 h-4"
            style={{ color: 'rgb(var(--accent))' }}
          />
          Save to Confluence
        </span>
      </div>
      <div className="p-4 space-y-4">
        <p className="text-xs text-fg-muted">
          Save your security analysis to a Confluence page for team collaboration.
        </p>

        {saveStatus !== 'idle' && (
          <div
            className="panel p-3 text-xs flex items-center gap-2"
            style={
              saveStatus === 'success'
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
            {saveStatus === 'success' ? (
              <CheckCircleIcon className="h-4 w-4 flex-shrink-0" />
            ) : (
              <ExclamationTriangleIcon className="h-4 w-4 flex-shrink-0" />
            )}
            <span>{saveMessage}</span>
          </div>
        )}

        <div>
          <label className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
            Confluence space
          </label>
          <select
            value={selectedSpace}
            onChange={(e) => setSelectedSpace(e.target.value)}
            className="input mt-1.5"
          >
            <option value="">Select a space…</option>
            {spaces.map((space) => (
              <option key={space.key} value={space.key}>
                {space.name} ({space.key})
              </option>
            ))}
          </select>
          {spaces.length === 0 && (
            <p className="text-2xs text-fg-subtle mt-1">
              No Confluence spaces available. Please configure the integration first.
            </p>
          )}
        </div>

        <div>
          <label className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
            Page title
          </label>
          <input
            type="text"
            value={pageTitle}
            onChange={(e) => setPageTitle(e.target.value)}
            className="input mt-1.5"
            placeholder="Enter page title…"
          />
        </div>

        <div>
          <label className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
            Parent page ID (optional)
          </label>
          <input
            type="text"
            value={parentPageId}
            onChange={(e) => setParentPageId(e.target.value)}
            className="input mt-1.5 font-mono"
            placeholder="Enter parent page ID to create as child page…"
          />
          <p className="text-2xs text-fg-subtle mt-1">
            Leave empty to create as a top-level page.
          </p>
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
                  checked={selectedSections[key as keyof typeof selectedSections]}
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

        <div>
          <label className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
            Additional notes (optional)
          </label>
          <textarea
            value={customNotes}
            onChange={(e) => setCustomNotes(e.target.value)}
            rows={3}
            className="input mt-1.5"
            placeholder="Add any additional notes or context…"
          />
        </div>

        <div className="flex justify-end pt-2 border-t border-border">
          <button
            onClick={handleSave}
            disabled={
              isSaving ||
              !selectedSpace ||
              Object.values(selectedSections).every((included) => !included)
            }
            className="btn btn-primary disabled:opacity-50"
          >
            {isSaving ? (
              <>
                <div className="animate-spin rounded-full h-3.5 w-3.5 border-2 border-white/30 border-t-white" />
                Saving…
              </>
            ) : (
              <>
                <BuildingOfficeIcon className="h-3.5 w-3.5" />
                Save to Confluence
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

        <div
          className="panel p-3 text-xs flex items-start gap-2"
          style={{
            borderColor: 'rgb(var(--accent) / 0.4)',
            background: 'rgb(var(--accent) / 0.05)',
          }}
        >
          <BuildingOfficeIcon
            className="h-4 w-4 flex-shrink-0 mt-0.5"
            style={{ color: 'rgb(var(--accent))' }}
          />
          <div>
            <h4 className="font-semibold text-fg mb-0.5">
              About Confluence integration
            </h4>
            <p className="text-fg-muted">
              This will create a new page in your selected Confluence space with the
              security analysis results. The page will include formatted content with
              tables, proper headings, and all selected sections.
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
