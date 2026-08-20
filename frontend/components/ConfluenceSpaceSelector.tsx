import React, { useState, useEffect } from 'react'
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
  onSpaceSelected: (spaceKey: string) => void
  onIndexSpace: (spaceKey: string) => void
  isIndexing?: boolean
}

const ConfluenceSpaceSelector: React.FC<ConfluenceSpaceSelectorProps> = ({
  integrationName,
  onSpaceSelected,
  onIndexSpace,
  isIndexing = false,
}) => {
  const [spaces, setSpaces] = useState<Space[]>([])
  const [selectedSpace, setSelectedSpace] = useState<string>('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string>('')

  useEffect(() => {
    fetchSpaces()
  }, [integrationName])

  const fetchSpaces = async () => {
    setLoading(true)
    setError('')
    try {
      const response = await apiClient(
        `/api/integrations/${integrationName}/spaces`
      )
      const data = await response.json()

      if (response.ok) {
        setSpaces(
          (data.spaces || []).map((s: Space & { id?: string }) => ({
            ...s,
            key: s.key || s.id || '',
            status: s.status || 'current',
          }))
        )
      } else {
        setError(data.detail || data.error || 'Failed to fetch spaces')
      }
    } catch (err) {
      setError('Network error while fetching spaces')
    } finally {
      setLoading(false)
    }
  }

  const handleSpaceChange = (spaceKey: string) => {
    setSelectedSpace(spaceKey)
    onSpaceSelected(spaceKey)
  }

  const handleIndexSpace = async () => {
    if (!selectedSpace) return
    onIndexSpace(selectedSpace)
  }

  const selected = spaces.find((s) => s.key === selectedSpace)

  return (
    <div className="panel">
      <div className="panel-header">
        <span>Select space or database</span>
      </div>
      <div className="p-4 space-y-3">
        {loading && (
          <div className="text-xs text-fg-muted flex items-center gap-2">
            <div className="w-3 h-3 rounded-full border-2 border-border border-t-accent animate-spin" />
            Loading available spaces…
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
            <div>
              <label
                htmlFor="space-select"
                className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle"
              >
                Available spaces
              </label>
              <select
                id="space-select"
                value={selectedSpace}
                onChange={(e) => handleSpaceChange(e.target.value)}
                className="input mt-1.5"
                disabled={spaces.length === 0}
              >
                <option value="">Select a space…</option>
                {spaces.map((space) => (
                  <option key={space.key} value={space.key}>
                    {space.name} ({space.key}) — {space.type}
                  </option>
                ))}
              </select>
            </div>

            {selected && (
              <div className="panel p-3 bg-panel-2">
                <h4 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
                  Selected space details
                </h4>
                <dl className="text-xs text-fg-muted grid grid-cols-[auto_1fr] gap-x-2 gap-y-0.5">
                  <dt className="font-semibold text-fg">Name:</dt>
                  <dd>{selected.name}</dd>
                  <dt className="font-semibold text-fg">Key:</dt>
                  <dd className="font-mono">{selectedSpace}</dd>
                  <dt className="font-semibold text-fg">Type:</dt>
                  <dd>{selected.type}</dd>
                  <dt className="font-semibold text-fg">Status:</dt>
                  <dd>{selected.status}</dd>
                  {selected.description && (
                    <>
                      <dt className="font-semibold text-fg">Description:</dt>
                      <dd>{selected.description}</dd>
                    </>
                  )}
                </dl>
              </div>
            )}

            <div className="flex gap-2">
              <button
                onClick={handleIndexSpace}
                disabled={!selectedSpace || isIndexing}
                className="btn btn-primary disabled:opacity-50"
              >
                {isIndexing ? 'Indexing…' : 'Index space'}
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
            No Confluence spaces available. Please check your integration
            configuration.
          </div>
        )}
      </div>
    </div>
  )
}

export default ConfluenceSpaceSelector
