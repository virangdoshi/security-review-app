import React, { useState, useEffect, useCallback } from 'react'
import { apiClient } from '../lib/apiClient'

interface Space {
  key: string
  name: string
  type: string
  description: string
  status: string
}

interface ConfluenceSpaceSelectorProps {
  integrationName: string
  /** Called when user saves selection (multi-select). Triggers persist + reindex. */
  onSaveSelection: (spaceKeys: string[]) => void | Promise<void>
  isIndexing?: boolean
  scopeLabel?: string
}

const ConfluenceSpaceSelector: React.FC<ConfluenceSpaceSelectorProps> = ({
  integrationName,
  onSaveSelection,
  isIndexing = false,
  scopeLabel,
}) => {
  const isNotion = integrationName.toLowerCase() === 'notion'
  const label = scopeLabel || (isNotion ? 'databases' : 'spaces')
  const [spaces, setSpaces] = useState<Space[]>([])
  const [selectedKeys, setSelectedKeys] = useState<string[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string>('')
  const [saving, setSaving] = useState(false)

  const fetchSpaces = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const response = await apiClient(
        `/api/integrations/${integrationName}/spaces`
      )
      const data = await response.json()

      if (response.ok) {
        const mapped = (data.spaces || []).map((s: Space & { id?: string }) => ({
          ...s,
          key: s.key || s.id || '',
          status: s.status || 'current',
        }))
        setSpaces(mapped)
        const preset = (data.selected_spaces || []).map(String).filter(Boolean)
        if (preset.length) {
          setSelectedKeys(preset)
        }
      } else {
        setError(data.detail || data.error || `Failed to fetch ${label}`)
      }
    } catch (err) {
      setError(`Network error while fetching ${label}`)
    } finally {
      setLoading(false)
    }
  }, [integrationName, label])

  useEffect(() => {
    fetchSpaces()
  }, [fetchSpaces])

  const toggleKey = (key: string) => {
    setSelectedKeys((prev) =>
      prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key]
    )
  }

  const handleSaveAndIndex = async () => {
    setSaving(true)
    try {
      await onSaveSelection(selectedKeys)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="panel">
      <div className="panel-header">
        <span>Select {label}</span>
      </div>
      <div className="p-4 space-y-3">
        {loading && (
          <div className="text-xs text-fg-muted flex items-center gap-2">
            <div className="w-3 h-3 rounded-full border-2 border-border border-t-accent animate-spin" />
            Loading available {label}…
          </div>
        )}

        {error && (
          <div
            className="panel p-2.5 text-xs"
            style={{
              borderColor: 'rgb(var(--bad) / 0.4)',
              background: 'rgb(var(--bad) / 0.05)',
              color: 'rgb(var(--bad))',
            }}
          >
            Error: {error}
          </div>
        )}

        {!loading && !error && (
          <>
            <p className="text-xs text-fg-muted">
              Optionally narrow which {label} to include. Leave all unchecked to
              index <strong>everything</strong> shared with the integration (default).
              Saving starts a reindex so search can find those pages.
            </p>
            <div className="max-h-64 overflow-y-auto space-y-1 border border-border rounded p-2">
              {spaces.map((space) => (
                <label
                  key={space.key}
                  className="flex items-start gap-2 cursor-pointer p-1.5 rounded hover:bg-panel-2"
                >
                  <input
                    type="checkbox"
                    className="mt-0.5 h-3.5 w-3.5"
                    checked={selectedKeys.includes(space.key)}
                    onChange={() => toggleKey(space.key)}
                    style={{ accentColor: 'rgb(var(--accent))' }}
                  />
                  <span className="text-xs text-fg">
                    <span className="font-medium">{space.name}</span>
                    <span className="text-fg-subtle font-mono ml-1 text-2xs">
                      {space.key}
                    </span>
                  </span>
                </label>
              ))}
            </div>

            <div className="text-2xs text-fg-subtle">
              {selectedKeys.length} {label} selected
            </div>

            <div className="flex gap-2">
              <button
                onClick={handleSaveAndIndex}
                disabled={saving || isIndexing}
                className="btn btn-primary disabled:opacity-50"
              >
                {saving || isIndexing ? 'Saving & indexing…' : 'Save & reindex'}
              </button>

              <button
                type="button"
                onClick={() => {
                  setSelectedKeys([])
                }}
                disabled={saving || isIndexing || selectedKeys.length === 0}
                className="btn btn-outline disabled:opacity-50"
              >
                Clear (index all)
              </button>

              <button
                onClick={fetchSpaces}
                disabled={loading}
                className="btn btn-outline disabled:opacity-50"
              >
                Refresh
              </button>
            </div>
          </>
        )}

        {spaces.length === 0 && !loading && !error && (
          <div className="text-xs text-fg-muted">
            {isNotion
              ? 'No Notion databases available. Share databases with your integration in Notion, then refresh.'
              : 'No Confluence spaces available. Please check your integration configuration.'}
          </div>
        )}
      </div>
    </div>
  )
}

export default ConfluenceSpaceSelector
