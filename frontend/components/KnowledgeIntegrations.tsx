'use client'

import { useState, useEffect } from 'react'
import {
  ServerIcon,
  PlusIcon,
  CheckCircleIcon,
  ExclamationTriangleIcon,
  DocumentMagnifyingGlassIcon,
  BuildingOfficeIcon,
  DocumentTextIcon,
  XMarkIcon,
} from '@heroicons/react/24/outline'
import { formatToLocalDate } from '../lib/dateUtils'
import { apiClient } from '../lib/apiClient'
import { KNOWLEDGE_INTEGRATIONS } from '../lib/integrationsCatalog'
import ConfluenceSpaceSelector from './ConfluenceSpaceSelector'

interface Integration {
  name: string
  type: string
  status: string
  last_sync?: string
  document_count: number
}

interface SearchResult {
  id: string
  title: string
  content: string
  source_type: string
  source_url: string
  last_modified: string
  document_type: string
  security_relevance: number
  tags: string[]
  metadata: any
  components?: string[]
  technologies?: string[]
  security_controls?: string[]
  stakeholders?: string[]
  version?: string
  author?: string
  compliance_standards?: string[]
}

export interface KnowledgeIntegrationsProps {
  /** `settings`: embedded on Settings (no document search); `full`: Integrations page. */
  layout?: 'full' | 'settings'
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
}

export default function KnowledgeIntegrations({ layout = 'full' }: KnowledgeIntegrationsProps) {
  const inSettings = layout === 'settings'

  const [integrations, setIntegrations] = useState<Integration[]>([])
  const [searchResults, setSearchResults] = useState<SearchResult[]>([])
  const [searchQuery, setSearchQuery] = useState('')
  const [isSearching, setIsSearching] = useState(false)
  const [showConnectModal, setShowConnectModal] = useState(false)
  const [showSpaceConfigModal, setShowSpaceConfigModal] = useState(false)
  const [selectedIntegration, setSelectedIntegration] = useState('')
  const [selectedIntegrationForSpaces, setSelectedIntegrationForSpaces] = useState('')
  const [credentials, setCredentials] = useState<Record<string, string>>({})
  const [isLoading, setIsLoading] = useState(false)
  const [documentTypes, setDocumentTypes] = useState<any[]>([])
  const [selectedDocType, setSelectedDocType] = useState('')
  const [securityRelevantOnly, setSecurityRelevantOnly] = useState(false)
  const [indexStats, setIndexStats] = useState<any>(null)

  useEffect(() => {
    loadIntegrations()
    loadDocumentTypes()
    loadIndexStats()
  }, [])

  const loadIntegrations = async () => {
    try {
      const response = await apiClient('/api/integrations')
      if (!response.ok) {
        setIntegrations([])
        return
      }
      const data = await response.json()

      const mapped = (data.integrations || []).map((integration: any) => ({
        name: integration.integration_name,
        type: integration.integration_type,
        status: integration.connection_status || 'unknown',
        last_sync: integration.last_sync,
        document_count: integration.document_count || 0,
      }))

      setIntegrations(mapped)
    } catch (error) {
      console.error('Failed to load integrations:', error)
    }
  }

  const loadDocumentTypes = async () => {
    try {
      const response = await apiClient('/api/integrations/document-types')
      const data = await response.json()
      setDocumentTypes(data.document_types || [])
    } catch (error) {
      console.error('Failed to load document types:', error)
    }
  }

  const loadIndexStats = async () => {
    try {
      const response = await apiClient('/api/integrations/index-stats')
      if (!response.ok) {
        setIndexStats(null)
        return
      }
      const data = await response.json()
      setIndexStats(data)
    } catch (error) {
      setIndexStats(null)
    }
  }

  const handleConnect = async () => {
    if (!selectedIntegration) return

    setIsLoading(true)
    try {
      const payload = {
        integration_type: selectedIntegration,
        credentials: credentials,
        config:
          selectedIntegration === 'confluence'
            ? { base_url: credentials.base_url }
            : {},
      }

      const response = await apiClient(`/api/integrations/${selectedIntegration}/connect`, {
        method: 'POST',
        body: JSON.stringify(payload),
      })

      if (response.ok) {
        setShowConnectModal(false)
        setCredentials({})
        setSelectedIntegration('')
        loadIntegrations()
      } else {
        const body = await response.json().catch(() => ({}))
        throw new Error(body.detail || 'Connection failed')
      }
    } catch (error) {
      console.error('Failed to connect integration:', error)
      alert(error instanceof Error ? error.message : 'Connection failed')
    } finally {
      setIsLoading(false)
    }
  }

  const handleDisconnect = async (slug: string) => {
    if (!confirm(`Disconnect ${slug}? Stored credentials will be removed.`)) return
    try {
      const response = await apiClient(`/api/integrations/${slug}`, {
        method: 'DELETE',
      })
      if (!response.ok) {
        const body = await response.json().catch(() => ({}))
        throw new Error(body.detail || 'Disconnect failed')
      }
      loadIntegrations()
    } catch (error) {
      console.error('Failed to disconnect:', error)
      alert(error instanceof Error ? error.message : 'Disconnect failed')
    }
  }

  const handleSearch = async () => {
    setIsSearching(true)
    try {
      const params = new URLSearchParams()
      if (searchQuery.trim()) params.append('query', searchQuery.trim())
      params.append('limit', '20')

      const response = await apiClient(`/api/integrations/engineering-documents?${params}`)

      const data = await response.json()
      let results = data.results || []
      if (selectedDocType) {
        results = results.filter(
          (r: { document_type?: string }) =>
            (r.document_type || '').toLowerCase() === selectedDocType.toLowerCase()
        )
      }
      if (securityRelevantOnly) {
        results = results.filter(
          (r: { security_relevance?: number }) => (r.security_relevance || 0) >= 5
        )
      }
      setSearchResults(results)
    } catch (error) {
      console.error('Search failed:', error)
    } finally {
      setIsSearching(false)
    }
  }

  const handleConfigureSpaces = (integrationName: string) => {
    setSelectedIntegrationForSpaces(integrationName)
    setShowSpaceConfigModal(true)
  }

  const handleSpaceConfigUpdate = async (selectedSpaces: string[]) => {
    try {
      const response = await apiClient(
        `/api/integrations/${selectedIntegrationForSpaces}/spaces`,
        {
          method: 'PUT',
          body: JSON.stringify(selectedSpaces),
        }
      )

      if (response.ok) {
        setShowSpaceConfigModal(false)
        setSelectedIntegrationForSpaces('')
        loadIntegrations()
        alert(
          'Scope saved. Reindex started in the background — search should refresh shortly.'
        )
      } else {
        throw new Error('Failed to update space configuration')
      }
    } catch (error) {
      console.error('Failed to update space configuration:', error)
      alert(error instanceof Error ? error.message : 'Failed to update scope')
    }
  }

  const getIntegrationIcon = (type: string) => {
    switch (type.toLowerCase()) {
      case 'confluence':
        return <BuildingOfficeIcon className="h-4 w-4" />
      case 'notion':
        return <DocumentTextIcon className="h-4 w-4" />
      default:
        return <ServerIcon className="h-4 w-4" />
    }
  }

  const totalDocs =
    indexStats?.index_statistics?.total_documents ??
    integrations.reduce((sum, i) => sum + i.document_count, 0)

  return (
    <div className={inSettings ? 'p-5' : 'p-5 space-y-5'}>
      {inSettings ? (
        <div className="mb-4 flex items-start gap-3">
          <div
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded border border-border"
            style={{
              backgroundColor: 'rgb(var(--accent) / 0.12)',
              color: 'rgb(var(--accent))',
            }}
          >
            <ServerIcon className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-fg">Knowledge sources</h2>
            <p className="mt-0.5 text-xs text-fg-muted">
              Connect Confluence or Notion — stored per user.
            </p>
          </div>
        </div>
      ) : (
        <div>
          <h2 className="text-sm font-semibold text-fg">Integrations</h2>
          <p className="mt-0.5 text-xs text-fg-muted">
            Connect internal sources to enhance security analysis with company-specific policies
            and standards.
          </p>
        </div>
      )}

      {!inSettings && indexStats && (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <div className="kpi">
            <div className="kpi-label">Total documents</div>
            <div className="kpi-value">{totalDocs}</div>
          </div>
          <div className="kpi">
            <div className="kpi-label">Connected sources</div>
            <div className="kpi-value">
              {integrations.filter((i) => i.status === 'connected').length}
            </div>
          </div>
          <div className="kpi">
            <div className="kpi-label">Total integrations</div>
            <div className="kpi-value">
              {indexStats.index_statistics?.total_integrations ?? integrations.length}
            </div>
          </div>
          <div className="kpi">
            <div className="kpi-label">Index size</div>
            <div className="kpi-value">
              {indexStats.index_statistics?.index_size_mb
                ? `${indexStats.index_statistics.index_size_mb.toFixed(1)}MB`
                : 'N/A'}
            </div>
          </div>
        </div>
      )}

      {!inSettings && indexStats?.index_statistics?.integrations && (
        <div className="panel">
          <div className="panel-header">
            <span>Documents by integration</span>
          </div>
          <div className="panel-body flex flex-wrap gap-1.5">
            {Object.entries(indexStats.index_statistics.integrations).map(([name, count]) => (
              <span
                key={name}
                className="text-xs px-2 py-1 rounded border border-border bg-panel-2 text-fg"
              >
                <span className="font-medium">{name}:</span>{' '}
                <span className="text-accent tabular-nums">{count as number}</span>
              </span>
            ))}
          </div>
        </div>
      )}

      <div className={inSettings ? 'mt-4' : ''}>
        <div className="flex items-center justify-between gap-3 mb-3">
          <div className="min-w-0">
            <h3 className="text-sm font-semibold text-fg">Connected sources</h3>
            {inSettings && (
              <p className="mt-0.5 text-xs text-fg-muted">
                Integrations you have linked for document indexing.
              </p>
            )}
          </div>
          <button onClick={() => setShowConnectModal(true)} className="btn btn-primary">
            <PlusIcon className="w-3.5 h-3.5" />
            Add integration
          </button>
        </div>

        <div
          className={
            inSettings
              ? 'flex flex-col gap-2'
              : 'grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3'
          }
        >
          {integrations.map((integration) => (
            <div key={integration.name} className="panel">
              <div className="panel-body space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="text-fg-muted">{getIntegrationIcon(integration.type)}</span>
                    <span className="font-medium text-fg truncate">{integration.name}</span>
                  </div>
                  {integration.status === 'connected' ? (
                    <span className="badge badge-ok">
                      <CheckCircleIcon className="w-3 h-3" />
                      Connected
                    </span>
                  ) : (
                    <span className="badge badge-warn">
                      <ExclamationTriangleIcon className="w-3 h-3" />
                      {integration.status}
                    </span>
                  )}
                </div>

                <dl className="grid grid-cols-[5.5rem_1fr] gap-x-3 gap-y-1 text-xs">
                  <dt className="text-fg-subtle">Type</dt>
                  <dd className="font-medium text-fg">{integration.type}</dd>
                  <dt className="text-fg-subtle">Documents</dt>
                  <dd className="font-medium text-fg tabular-nums">{integration.document_count}</dd>
                  {integration.last_sync && (
                    <>
                      <dt className="text-fg-subtle">Last sync</dt>
                      <dd className="font-medium text-fg">
                        {formatToLocalDate(integration.last_sync)}
                      </dd>
                    </>
                  )}
                </dl>

                {(integration.type === 'confluence' || integration.type === 'notion') &&
                  integration.status === 'connected' && (
                  <div className="pt-2 border-t border-border space-y-2">
                    <button
                      onClick={() => handleConfigureSpaces(integration.name)}
                      className="btn btn-outline w-full"
                    >
                      <BuildingOfficeIcon className="w-3.5 h-3.5" />
                      {integration.type === 'notion'
                        ? 'Configure databases'
                        : 'Configure spaces'}
                    </button>
                    <button
                      onClick={() => void handleDisconnect(integration.name)}
                      className="btn btn-outline w-full text-red-500"
                    >
                      Disconnect
                    </button>
                  </div>
                )}
                {integration.status !== 'connected' && (
                  <div className="pt-2 border-t border-border">
                    <button
                      onClick={() => void handleDisconnect(integration.name)}
                      className="btn btn-outline w-full text-red-500"
                    >
                      Disconnect
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}

          {integrations.length === 0 && (
            <div
              className={`${
                inSettings ? 'w-full' : 'col-span-full'
              } panel p-6 text-center flex flex-col items-center gap-2`}
            >
              <ServerIcon className="w-8 h-8 text-fg-subtle" />
              <p className="text-sm text-fg-muted">No integrations connected yet.</p>
              <button onClick={() => setShowConnectModal(true)} className="btn btn-outline mt-1">
                Connect your first integration
              </button>
            </div>
          )}
        </div>
      </div>

      {!inSettings && (
        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-fg">Search engineering documents</h3>

          <div className="grid grid-cols-1 md:grid-cols-4 gap-2">
            <div className="md:col-span-2">
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
                placeholder="Search PRDs, design docs, architecture diagrams…"
                className="input"
              />
            </div>

            <select
              value={selectedDocType}
              onChange={(e) => setSelectedDocType(e.target.value)}
              className="input"
            >
              <option value="">All document types</option>
              {documentTypes.map((type) => (
                <option key={type.value} value={type.value}>
                  {type.label}
                </option>
              ))}
            </select>

            <label className="flex items-center gap-2 text-xs text-fg-muted">
              <input
                type="checkbox"
                checked={securityRelevantOnly}
                onChange={(e) => setSecurityRelevantOnly(e.target.checked)}
                className="h-4 w-4 rounded border-border text-accent focus:ring-accent/40"
              />
              Security relevant only
            </label>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={handleSearch}
              disabled={!searchQuery.trim() && !securityRelevantOnly}
              className="btn btn-primary"
            >
              <DocumentMagnifyingGlassIcon className="w-3.5 h-3.5" />
              {isSearching ? 'Searching…' : 'Search'}
            </button>
            {(searchQuery || selectedDocType || securityRelevantOnly) && (
              <button
                onClick={() => {
                  setSearchQuery('')
                  setSelectedDocType('')
                  setSecurityRelevantOnly(false)
                  setSearchResults([])
                }}
                className="btn btn-outline"
              >
                Clear filters
              </button>
            )}
          </div>

          {searchResults.length > 0 && (
            <div className="space-y-2">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-fg-subtle">
                {searchResults.length} results
              </h4>

              {searchResults.map((result) => (
                <div key={result.id} className="panel">
                  <div className="panel-body space-y-2">
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex-1 min-w-0 space-y-1.5">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="text-fg-muted">
                            {getIntegrationIcon(result.source_type)}
                          </span>
                          <h5 className="text-sm font-medium text-fg truncate">{result.title}</h5>
                          <span
                            className={`badge ${
                              (result.security_relevance || 0) >= 8
                                ? 'badge-bad'
                                : (result.security_relevance || 0) >= 5
                                ? 'badge-warn'
                                : 'badge-neutral'
                            }`}
                          >
                            {(result.document_type || 'unknown')
                              .replace('_', ' ')
                              .replace(/\b\w/g, (l) => l.toUpperCase())}
                          </span>
                          {(result.security_relevance || 0) >= 7 && (
                            <span className="badge badge-accent">Security relevant</span>
                          )}
                        </div>

                        <p className="text-xs text-fg-muted line-clamp-2">{result.content}</p>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                          {result.components && result.components.length > 0 && (
                            <MetaPills
                              label="Components"
                              items={result.components}
                              tone="neutral"
                            />
                          )}
                          {result.technologies && result.technologies.length > 0 && (
                            <MetaPills
                              label="Technologies"
                              items={result.technologies}
                              tone="accent"
                            />
                          )}
                          {result.security_controls && result.security_controls.length > 0 && (
                            <MetaPills
                              label="Security controls"
                              items={result.security_controls}
                              tone="ok"
                              max={2}
                            />
                          )}
                          {result.compliance_standards && result.compliance_standards.length > 0 && (
                            <MetaPills
                              label="Compliance"
                              items={result.compliance_standards}
                              tone="accent"
                              max={4}
                            />
                          )}
                        </div>

                        <div className="flex items-center gap-4 text-2xs text-fg-subtle flex-wrap">
                          <span>Source: {result.source_type}</span>
                          <span>Updated: {formatToLocalDate(result.last_modified)}</span>
                          {result.author && <span>Author: {result.author}</span>}
                          {result.version && <span>v{result.version}</span>}
                          <div className="flex items-center gap-1.5">
                            <span>Security score:</span>
                            <div className="flex gap-0.5">
                              {[...Array(10)].map((_, i) => (
                                <div
                                  key={i}
                                  className="w-1.5 h-1.5 rounded-full"
                                  style={{
                                    backgroundColor:
                                      i < (result.security_relevance || 0)
                                        ? 'rgb(var(--ok))'
                                        : 'rgb(var(--border))',
                                  }}
                                />
                              ))}
                            </div>
                          </div>
                        </div>
                      </div>

                      <a
                        href={result.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-xs text-accent hover:underline flex-shrink-0"
                      >
                        View →
                      </a>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {showConnectModal && (
        <Modal onClose={() => setShowConnectModal(false)} title="Connect integration">
          <div className="space-y-3">
            <Field label="Integration type">
              <select
                value={selectedIntegration}
                onChange={(e) => setSelectedIntegration(e.target.value)}
                className="input"
              >
                <option value="">Select integration…</option>
                {KNOWLEDGE_INTEGRATIONS.map(({ id, label }) => (
                  <option key={id} value={id}>
                    {label}
                  </option>
                ))}
              </select>
            </Field>

            {selectedIntegration === 'confluence' && (
              <>
                <Field label="Base URL">
                  <input
                    type="text"
                    placeholder="https://your-company.atlassian.net"
                    value={credentials.base_url || ''}
                    onChange={(e) =>
                      setCredentials({ ...credentials, base_url: e.target.value })
                    }
                    className="input"
                  />
                </Field>
                <Field label="Username">
                  <input
                    type="text"
                    value={credentials.username || ''}
                    onChange={(e) =>
                      setCredentials({ ...credentials, username: e.target.value })
                    }
                    className="input"
                  />
                </Field>
                <Field label="API token">
                  <input
                    type="password"
                    value={credentials.api_token || ''}
                    onChange={(e) =>
                      setCredentials({ ...credentials, api_token: e.target.value })
                    }
                    className="input"
                  />
                </Field>
              </>
            )}

            {selectedIntegration === 'notion' && (
              <>
                <Field label="API key">
                  <input
                    type="password"
                    placeholder="secret_…"
                    value={credentials.api_key || ''}
                    onChange={(e) => setCredentials({ ...credentials, api_key: e.target.value })}
                    className="input"
                  />
                </Field>
                <p className="text-xs text-fg-muted">
                  Create an internal integration in Notion and share pages or databases with it.
                </p>
              </>
            )}
          </div>

          <div className="mt-4 flex gap-2">
            <button
              onClick={handleConnect}
              disabled={!selectedIntegration || isLoading}
              className="btn btn-primary flex-1"
            >
              {isLoading ? 'Connecting…' : 'Connect'}
            </button>
            <button
              onClick={() => {
                setShowConnectModal(false)
                setSelectedIntegration('')
                setCredentials({})
              }}
              className="btn btn-outline flex-1"
            >
              Cancel
            </button>
          </div>
        </Modal>
      )}

      {showSpaceConfigModal && (
        <Modal
          size="xl"
          onClose={() => {
            setShowSpaceConfigModal(false)
            setSelectedIntegrationForSpaces('')
          }}
          title={
            selectedIntegrationForSpaces === 'notion'
              ? 'Configure Notion databases'
              : 'Configure Confluence spaces'
          }
        >
          <ConfluenceSpaceSelector
            integrationName={selectedIntegrationForSpaces}
            onSaveSelection={handleSpaceConfigUpdate}
          />

          <div className="mt-4 flex justify-end">
            <button
              type="button"
              onClick={() => {
                setShowSpaceConfigModal(false)
                setSelectedIntegrationForSpaces('')
              }}
              className="btn btn-outline"
            >
              Close
            </button>
          </div>
        </Modal>
      )}
    </div>
  )
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <label className="mb-1 block text-xs font-medium text-fg-muted">{label}</label>
      {children}
    </div>
  )
}

function Modal({
  title,
  onClose,
  children,
  size = 'md',
}: {
  title: string
  onClose: () => void
  children: React.ReactNode
  size?: 'md' | 'xl'
}) {
  const widthCls = size === 'xl' ? 'max-w-4xl' : 'max-w-md'
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 animate-in">
      <div className={`panel shadow-pop w-full ${widthCls} max-h-[85vh] overflow-y-auto animate-up`}>
        <div className="panel-header">
          <span>{title}</span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="h-6 w-6 inline-flex items-center justify-center rounded text-fg-subtle hover:text-fg hover:bg-panel transition-colors"
          >
            <XMarkIcon className="w-4 h-4" />
          </button>
        </div>
        <div className="p-4">{children}</div>
      </div>
    </div>
  )
}

function MetaPills({
  label,
  items,
  tone,
  max = 3,
}: {
  label: string
  items: string[]
  tone: 'neutral' | 'accent' | 'ok'
  max?: number
}) {
  const toneCls =
    tone === 'accent' ? 'badge-accent' : tone === 'ok' ? 'badge-ok' : 'badge-neutral'
  const shown = items.slice(0, max)
  const rest = items.length - shown.length
  return (
    <div>
      <span className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
        {label}
      </span>
      <div className="flex flex-wrap gap-1 mt-1">
        {shown.map((item, idx) => (
          <span key={idx} className={`badge ${toneCls}`}>
            {item}
          </span>
        ))}
        {rest > 0 && <span className={`badge ${toneCls}`}>+{rest} more</span>}
      </div>
    </div>
  )
}
