'use client'

import { useState, useEffect } from 'react'
import { 
  ServerIcon, 
  PlusIcon, 
  CheckCircleIcon, 
  ExclamationTriangleIcon,
  DocumentMagnifyingGlassIcon,
  BuildingOfficeIcon,
  DocumentTextIcon
} from '@heroicons/react/24/outline'
import { formatToLocalDate } from '../lib/dateUtils';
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

export default function KnowledgeIntegrations() {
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
      console.log('Loading integrations from:', `${process.env.NEXT_PUBLIC_API_URL}/api/integrations`)
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/integrations`)
      const data = await response.json()
      console.log('Received integrations data:', data)
      
      // Map backend data structure to frontend expected format
      const mappedIntegrations = (data.integrations || []).map((integration: any) => ({
        name: integration.integration_name,
        type: integration.integration_type,
        status: integration.connection_status || 'unknown',
        last_sync: integration.last_sync,
        document_count: integration.document_count || 0
      }))
      
      setIntegrations(mappedIntegrations)
    } catch (error) {
      console.error('Failed to load integrations:', error)
    }
  }

  const loadDocumentTypes = async () => {
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/integrations/document-types`)
      const data = await response.json()
      setDocumentTypes(data.document_types || [])
    } catch (error) {
      console.error('Failed to load document types:', error)
    }
  }

  const loadIndexStats = async () => {
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/integrations/index-stats`)
      const data = await response.json()
      setIndexStats(data)
    } catch (error) {
      console.error('Failed to load index stats:', error)
    }
  }

  const handleConnect = async () => {
    if (!selectedIntegration) return

    setIsLoading(true)
    try {
      const payload = {
        integration_type: selectedIntegration,
        credentials: credentials,
        config: selectedIntegration === 'confluence' 
          ? { base_url: credentials.base_url }
          : selectedIntegration === 'sharepoint'
          ? { site_url: credentials.site_url }
          : {}
      }

      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/integrations/${selectedIntegration}/connect`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        }
      )

      if (response.ok) {
        setShowConnectModal(false)
        setCredentials({})
        setSelectedIntegration('')
        loadIntegrations()
      } else {
        throw new Error('Connection failed')
      }
    } catch (error) {
      console.error('Failed to connect integration:', error)
    } finally {
      setIsLoading(false)
    }
  }

  const handleSearch = async () => {
    if (!searchQuery.trim() && !securityRelevantOnly) return

    setIsSearching(true)
    try {
      const params = new URLSearchParams()
      if (searchQuery.trim()) params.append('query', searchQuery)
      if (selectedDocType) params.append('document_type', selectedDocType)
      if (securityRelevantOnly) params.append('security_relevant_only', 'true')
      params.append('limit', '20')

      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/integrations/engineering-documents?${params}`
      )
      
      const data = await response.json()
      setSearchResults(data.results || [])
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
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/integrations/${selectedIntegrationForSpaces}/spaces`,
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(selectedSpaces)
        }
      )

      if (response.ok) {
        setShowSpaceConfigModal(false)
        setSelectedIntegrationForSpaces('')
        loadIntegrations()
      } else {
        throw new Error('Failed to update space configuration')
      }
    } catch (error) {
      console.error('Failed to update space configuration:', error)
    }
  }

  const getIntegrationIcon = (type: string) => {
    switch (type.toLowerCase()) {
      case 'confluence':
        return <BuildingOfficeIcon className="h-5 w-5" />
      case 'notion':
        return <DocumentTextIcon className="h-5 w-5" />
      case 'sharepoint':
        return <ServerIcon className="h-5 w-5" />
      default:
        return <ServerIcon className="h-5 w-5" />
    }
  }

  return (
    <div className="max-w-6xl mx-auto">
      <div className="mb-8">
        <h2 className="text-2xl font-bold text-gray-900 mb-2">
          Integrations
        </h2>
        <p className="text-gray-600">
          Connect your internal integrations to enhance security analysis with company-specific policies and standards.
        </p>
      </div>

      {/* Index Statistics Summary */}
      {indexStats && (
        <div className="mb-8 bg-gradient-to-r from-blue-50 to-indigo-50 rounded-lg p-6 border border-blue-200">
          <h3 className="text-lg font-medium text-gray-900 mb-4">Integrations Overview</h3>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="text-center">
              <div className="text-3xl font-bold text-blue-600">
                {indexStats.index_statistics?.total_documents || 
                 integrations.reduce((sum, integration) => sum + integration.document_count, 0)}
              </div>
              <div className="text-sm text-gray-600">Total Documents</div>
            </div>
            <div className="text-center">
              <div className="text-3xl font-bold text-green-600">
                {integrations.filter(i => i.status === 'connected').length}
              </div>
              <div className="text-sm text-gray-600">Connected Sources</div>
            </div>
            <div className="text-center">
              <div className="text-3xl font-bold text-purple-600">
                {indexStats.index_statistics?.total_integrations || integrations.length}
              </div>
              <div className="text-sm text-gray-600">Total Integrations</div>
            </div>
            <div className="text-center">
              <div className="text-3xl font-bold text-orange-600">
                {indexStats.index_statistics?.index_size_mb ? 
                 `${indexStats.index_statistics.index_size_mb.toFixed(1)}MB` : 
                 'N/A'}
              </div>
              <div className="text-sm text-gray-600">Index Size</div>
            </div>
          </div>
          
          {indexStats.index_statistics?.integrations && (
            <div className="mt-4 pt-4 border-t border-blue-200">
              <div className="text-sm font-medium text-gray-700 mb-2">Documents by Integration:</div>
              <div className="flex flex-wrap gap-2">
                {Object.entries(indexStats.index_statistics.integrations).map(([name, count]) => (
                  <div key={name} className="px-3 py-1 bg-white rounded-full text-sm">
                    <span className="font-medium">{name}:</span> <span className="text-blue-600">{count as number}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Connected Integrations */}
      <div className="mb-8">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-medium text-gray-900">Connected Sources</h3>
          <button
            onClick={() => setShowConnectModal(true)}
            className="btn btn-primary"
          >
            <PlusIcon className="h-4 w-4 mr-2" />
            Add Integration
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {integrations.map((integration) => (
            <div key={integration.name} className="card">
              <div className="card-body">
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center space-x-2">
                    {getIntegrationIcon(integration.type)}
                    <span className="font-medium text-gray-900">{integration.name}</span>
                  </div>
                  {integration.status === 'connected' ? (
                    <CheckCircleIcon className="h-5 w-5 text-success-500" />
                  ) : (
                    <ExclamationTriangleIcon className="h-5 w-5 text-warning-500" />
                  )}
                </div>
                
                <div className="text-sm text-gray-600">
                  <div className="flex justify-between mb-1">
                    <span>Type:</span>
                    <span className="font-medium">{integration.type}</span>
                  </div>
                  <div className="flex justify-between mb-1">
                    <span>Documents:</span>
                    <span className="font-medium">{integration.document_count}</span>
                  </div>
                  {integration.last_sync && (
                    <div className="flex justify-between">
                      <span>Last sync:</span>
                      <span className="font-medium">
                        {formatToLocalDate(integration.last_sync)}
                      </span>
                    </div>
                  )}
                </div>

                {integration.type === 'confluence' && integration.status === 'connected' && (
                  <div className="mt-3 pt-3 border-t">
                    <button
                      onClick={() => handleConfigureSpaces(integration.name)}
                      className="btn btn-outline btn-sm w-full"
                    >
                      <BuildingOfficeIcon className="h-4 w-4 mr-2" />
                      Configure Spaces
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
          
          {integrations.length === 0 && (
            <div className="col-span-full text-center py-8 bg-gray-50 rounded-lg">
              <ServerIcon className="h-12 w-12 text-gray-400 mx-auto mb-3" />
              <p className="text-gray-600">No integrations connected yet</p>
              <button
                onClick={() => setShowConnectModal(true)}
                className="mt-3 btn btn-outline"
              >
                Connect Your First Integration
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Search Integrations */}
      <div className="mb-8">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Search Engineering Documents</h3>
        
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 mb-4">
          <div className="md:col-span-2">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && handleSearch()}
              placeholder="Search PRDs, design docs, architecture diagrams..."
              className="input w-full"
            />
          </div>
          
          <div>
            <select
              value={selectedDocType}
              onChange={(e) => setSelectedDocType(e.target.value)}
              className="input w-full"
            >
              <option value="">All Document Types</option>
              {documentTypes.map((type) => (
                <option key={type.value} value={type.value}>
                  {type.label}
                </option>
              ))}
            </select>
          </div>
          
          <div className="flex items-center space-x-2">
            <input
              type="checkbox"
              id="security-relevant"
              checked={securityRelevantOnly}
              onChange={(e) => setSecurityRelevantOnly(e.target.checked)}
              className="h-4 w-4 text-primary-600 focus:ring-primary-500 border-gray-300 rounded"
            />
            <label htmlFor="security-relevant" className="text-sm text-gray-700">
              Security Relevant Only
            </label>
          </div>
        </div>
        
        <div className="flex space-x-3 mb-4">
          <button
            onClick={handleSearch}
            disabled={!searchQuery.trim() && !securityRelevantOnly}
            className="btn btn-primary"
          >
            <DocumentMagnifyingGlassIcon className="h-4 w-4 mr-2" />
            {isSearching ? 'Searching...' : 'Search'}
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
              Clear Filters
            </button>
          )}
        </div>

        {/* Search Results */}
        {searchResults.length > 0 && (
          <div className="space-y-4">
            <h4 className="text-sm font-medium text-gray-700">
              Found {searchResults.length} results
            </h4>
            
            {searchResults.map((result) => (
              <div key={result.id} className="card">
                <div className="card-body">
                  <div className="flex items-start justify-between mb-2">
                    <div className="flex-1">
                      <div className="flex items-center space-x-2 mb-1">
                        {getIntegrationIcon(result.source_type)}
                        <h5 className="font-medium text-gray-900">{result.title}</h5>
                        <span className={`px-2 py-1 text-xs rounded-full ${
                          result.security_relevance >= 8 
                            ? 'bg-red-100 text-red-800' 
                            : result.security_relevance >= 5
                            ? 'bg-yellow-100 text-yellow-800'
                            : 'bg-gray-100 text-gray-800'
                        }`}>
                          {result.document_type.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase())}
                        </span>
                        {result.security_relevance >= 7 && (
                          <span className="px-2 py-1 text-xs bg-blue-100 text-blue-800 rounded-full">
                            Security Relevant
                          </span>
                        )}
                      </div>
                      <p className="text-sm text-gray-600 mb-2">{result.content}</p>
                      
                      {/* Enhanced Metadata Display */}
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-2 mb-2">
                        {result.components && result.components.length > 0 && (
                          <div>
                            <span className="text-xs font-medium text-gray-500">Components:</span>
                            <div className="flex flex-wrap gap-1 mt-1">
                              {result.components.slice(0, 3).map((component, idx) => (
                                <span key={idx} className="px-2 py-1 bg-gray-100 text-xs rounded">
                                  {component}
                                </span>
                              ))}
                              {result.components.length > 3 && (
                                <span className="px-2 py-1 bg-gray-100 text-xs rounded">
                                  +{result.components.length - 3} more
                                </span>
                              )}
                            </div>
                          </div>
                        )}
                        
                        {result.technologies && result.technologies.length > 0 && (
                          <div>
                            <span className="text-xs font-medium text-gray-500">Technologies:</span>
                            <div className="flex flex-wrap gap-1 mt-1">
                              {result.technologies.slice(0, 3).map((tech, idx) => (
                                <span key={idx} className="px-2 py-1 bg-blue-100 text-xs rounded text-blue-800">
                                  {tech}
                                </span>
                              ))}
                              {result.technologies.length > 3 && (
                                <span className="px-2 py-1 bg-blue-100 text-xs rounded text-blue-800">
                                  +{result.technologies.length - 3} more
                                </span>
                              )}
                            </div>
                          </div>
                        )}
                        
                        {result.security_controls && result.security_controls.length > 0 && (
                          <div>
                            <span className="text-xs font-medium text-gray-500">Security Controls:</span>
                            <div className="flex flex-wrap gap-1 mt-1">
                              {result.security_controls.slice(0, 2).map((control, idx) => (
                                <span key={idx} className="px-2 py-1 bg-green-100 text-xs rounded text-green-800">
                                  {control}
                                </span>
                              ))}
                              {result.security_controls.length > 2 && (
                                <span className="px-2 py-1 bg-green-100 text-xs rounded text-green-800">
                                  +{result.security_controls.length - 2} more
                                </span>
                              )}
                            </div>
                          </div>
                        )}
                        
                        {result.compliance_standards && result.compliance_standards.length > 0 && (
                          <div>
                            <span className="text-xs font-medium text-gray-500">Compliance:</span>
                            <div className="flex flex-wrap gap-1 mt-1">
                              {result.compliance_standards.map((standard, idx) => (
                                <span key={idx} className="px-2 py-1 bg-purple-100 text-xs rounded text-purple-800">
                                  {standard}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                      
                      <div className="flex items-center space-x-4 text-xs text-gray-500">
                        <span>Source: {result.source_type}</span>
                        <span>Updated: {formatToLocalDate(result.last_modified)}</span>
                        {result.author && <span>Author: {result.author}</span>}
                        {result.version && <span>v{result.version}</span>}
                        <div className="flex items-center space-x-1">
                          <span>Security Score:</span>
                          <div className="flex space-x-1">
                            {[...Array(10)].map((_, i) => (
                              <div
                                key={i}
                                className={`w-2 h-2 rounded-full ${
                                  i < result.security_relevance
                                    ? 'bg-green-500'
                                    : 'bg-gray-300'
                                }`}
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
                      className="ml-4 text-primary-600 hover:text-primary-700 text-sm"
                    >
                      View
                    </a>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Connect Modal */}
      {showConnectModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 max-w-md w-full">
            <h3 className="text-lg font-medium text-gray-900 mb-4">
              Connect Integration
            </h3>
            
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Integration Type
                </label>
                <select
                  value={selectedIntegration}
                  onChange={(e) => setSelectedIntegration(e.target.value)}
                  className="input"
                >
                  <option value="">Select integration...</option>
                  <option value="confluence">Confluence</option>
                  <option value="notion">Notion</option>
                  <option value="sharepoint">SharePoint</option>
                </select>
              </div>

              {selectedIntegration === 'confluence' && (
                <>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Base URL
                    </label>
                    <input
                      type="text"
                      placeholder="https://your-company.atlassian.net"
                      value={credentials.base_url || ''}
                      onChange={(e) => setCredentials({...credentials, base_url: e.target.value})}
                      className="input"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Username
                    </label>
                    <input
                      type="text"
                      value={credentials.username || ''}
                      onChange={(e) => setCredentials({...credentials, username: e.target.value})}
                      className="input"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      API Token
                    </label>
                    <input
                      type="password"
                      value={credentials.api_token || ''}
                      onChange={(e) => setCredentials({...credentials, api_token: e.target.value})}
                      className="input"
                    />
                  </div>
                </>
              )}

              {selectedIntegration === 'notion' && (
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    API Key
                  </label>
                  <input
                    type="password"
                    placeholder="secret_..."
                    value={credentials.api_key || ''}
                    onChange={(e) => setCredentials({...credentials, api_key: e.target.value})}
                    className="input"
                  />
                </div>
              )}

              {selectedIntegration === 'sharepoint' && (
                <>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Site URL
                    </label>
                    <input
                      type="text"
                      placeholder="https://your-company.sharepoint.com"
                      value={credentials.site_url || ''}
                      onChange={(e) => setCredentials({...credentials, site_url: e.target.value})}
                      className="input"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Client ID
                    </label>
                    <input
                      type="text"
                      value={credentials.client_id || ''}
                      onChange={(e) => setCredentials({...credentials, client_id: e.target.value})}
                      className="input"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Client Secret
                    </label>
                    <input
                      type="password"
                      value={credentials.client_secret || ''}
                      onChange={(e) => setCredentials({...credentials, client_secret: e.target.value})}
                      className="input"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Tenant ID
                    </label>
                    <input
                      type="text"
                      value={credentials.tenant_id || ''}
                      onChange={(e) => setCredentials({...credentials, tenant_id: e.target.value})}
                      className="input"
                    />
                  </div>
                </>
              )}
            </div>

            <div className="flex space-x-3 mt-6">
              <button
                onClick={handleConnect}
                disabled={!selectedIntegration || isLoading}
                className="btn btn-primary flex-1"
              >
                {isLoading ? 'Connecting...' : 'Connect'}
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
          </div>
        </div>
      )}

      {/* Space Configuration Modal */}
      {showSpaceConfigModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 max-w-4xl w-full max-h-[80vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-medium text-gray-900">
                Configure Confluence Spaces
              </h3>
              <button
                onClick={() => {
                  setShowSpaceConfigModal(false)
                  setSelectedIntegrationForSpaces('')
                }}
                className="text-gray-400 hover:text-gray-600"
              >
                ×
              </button>
            </div>
            
            <ConfluenceSpaceSelector
              integrationName={selectedIntegrationForSpaces}
              onSpaceSelected={(spaceKey: string) => {
                // Space selection handled by ConfluenceSpaceSelector
              }}
              onIndexSpace={(spaceKey: string) => {
                // This could be used to trigger indexing of a specific space
                handleSpaceConfigUpdate([spaceKey])
              }}
            />
            
            <div className="mt-4 flex justify-end">
              <button
                onClick={() => {
                  setShowSpaceConfigModal(false)
                  setSelectedIntegrationForSpaces('')
                }}
                className="btn btn-outline"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
