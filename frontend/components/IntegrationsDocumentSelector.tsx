'use client'

import { useState, useEffect, useRef } from 'react'
import { DocumentIcon, MagnifyingGlassIcon, ServerIcon, LinkIcon, XMarkIcon } from '@heroicons/react/24/outline'
import { formatToLocalDate } from '../lib/dateUtils';
import { Document } from '@/types'

interface KnowledgeDocument {
  id: string
  title: string
  content: string
  source_type: string
  source_url?: string
  last_modified?: string
  security_relevant?: boolean
  tags?: string[]
  metadata?: any
  preview?: string
}

interface IntegrationsDocumentSelectorProps {
  onDocumentSelected: (document: Document) => void
}

export default function IntegrationsDocumentSelector({ onDocumentSelected }: IntegrationsDocumentSelectorProps) {
  const [documents, setDocuments] = useState<KnowledgeDocument[]>([])
  const [loading, setLoading] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedDocument, setSelectedDocument] = useState<KnowledgeDocument | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [suggestions, setSuggestions] = useState<KnowledgeDocument[]>([])
  const [showSuggestions, setShowSuggestions] = useState(false)
  const [urlInput, setUrlInput] = useState('')
  const [showUrlInput, setShowUrlInput] = useState(false)
  const [urlLoading, setUrlLoading] = useState(false)
  const [inputMode, setInputMode] = useState<'search' | 'url'>('search')
  const searchRef = useRef<HTMLDivElement>(null)

  const last5Key = 'last5_integrations'

  const readLast5 = (): KnowledgeDocument[] => {
    try {
      const raw = localStorage.getItem(last5Key)
      if (!raw) return []
      const parsed = JSON.parse(raw)
      return Array.isArray(parsed) ? parsed : []
    } catch {
      return []
    }
  }

  const writeLast5 = (docs: KnowledgeDocument[]) => {
    try {
      localStorage.setItem(last5Key, JSON.stringify(docs.slice(0, 5)))
    } catch {
      return
    }
  }

  const upsertLast5 = (doc: KnowledgeDocument) => {
    const current = readLast5()
    const next = [doc, ...current.filter(d => d.id !== doc.id)].slice(0, 5)
    writeLast5(next)
  }

  const fetchSuggestions = async (query: string) => {
    if (query.length < 2) {
      setSuggestions([])
      setShowSuggestions(false)
      return
    }

    try {
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/integrations/document-suggestions?query=${encodeURIComponent(query)}&limit=8`
      )
      
      if (response.ok) {
        const data = await response.json()
        setSuggestions(data.suggestions || [])
        setShowSuggestions(true)
      }
    } catch (err) {
      console.error('Error fetching suggestions:', err)
      setSuggestions([])
    }
  }

  const fetchDocumentByUrl = async (url: string) => {
    setUrlLoading(true)
    setError(null)

    try {
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/fetch-document-by-url`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({ url })
        }
      )

      if (!response.ok) {
        throw new Error(`Failed to fetch document: ${response.status}`)
      }

      const data = await response.json()
      if (data.success && data.document) {
        const urlDoc: KnowledgeDocument = {
          id: data.document.id,
          title: data.document.title,
          content: data.document.content,
          source_type: data.document.source_type,
          source_url: data.document.source_url,
          last_modified: data.document.last_modified,
          security_relevant: data.document.security_relevance,
          tags: data.document.tags,
          metadata: data.document.metadata
        }
        
        setSelectedDocument(urlDoc)
        setDocuments([urlDoc])
        upsertLast5(urlDoc)
        setUrlInput('')
        setShowUrlInput(false)
      }
    } catch (err) {
      console.error('Error fetching document by URL:', err)
      setError(err instanceof Error ? err.message : 'Failed to fetch document from URL')
    } finally {
      setUrlLoading(false)
    }
  }

  const fetchDocuments = async (query: string = '') => {
    setLoading(true)
    setError(null)

    try {
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/integrations/engineering-documents${query ? `?query=${encodeURIComponent(query)}` : ''}`
      )

      if (!response.ok) {
        throw new Error(`Failed to fetch documents: ${response.status}`)
      }

      const data = await response.json()
      setDocuments(data.results || [])
    } catch (err) {
      console.error('Error fetching Integrations documents:', err)
      setError(err instanceof Error ? err.message : 'Failed to fetch documents')
      setDocuments([])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchDocuments()
  }, [])

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (searchRef.current && !searchRef.current.contains(event.target as Node)) {
        setShowSuggestions(false)
      }
    }

    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value
    setSearchQuery(value)
    if (inputMode === 'search') {
      fetchSuggestions(value)
    }
  }

  const handleSuggestionClick = (suggestion: KnowledgeDocument) => {
    setSearchQuery(suggestion.title)
    setShowSuggestions(false)
    setSelectedDocument(suggestion)
    setDocuments([suggestion])
  }

  const handleUrlSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (urlInput.trim()) {
      fetchDocumentByUrl(urlInput.trim())
    }
  }

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    setShowSuggestions(false)
    if (inputMode === 'search') {
      fetchDocuments(searchQuery)
    }
  }

  const handleDocumentSelect = (integrationsDoc: KnowledgeDocument) => {
    setSelectedDocument(integrationsDoc)
    upsertLast5(integrationsDoc)
  }

  const handleUseDocument = () => {
    if (!selectedDocument) return

    upsertLast5(selectedDocument)

    // Convert Integrations document to Document type
    const document: Document = {
      id: selectedDocument.id,
      filename: selectedDocument.title,
      document_type: 'markdown', // Treat Integrations docs as markdown
      uploaded_at: selectedDocument.last_modified || new Date().toISOString(),
      size_bytes: selectedDocument.content.length,
      status: 'uploaded',
      content: selectedDocument.content,
      metadata: {
        source_url: selectedDocument.source_url,
        source_type: selectedDocument.source_type,
        tags: selectedDocument.tags
      }
    }

    onDocumentSelected(document)
  }

  return (
    <div className="space-y-6">

      {(() => {
        const last5 = typeof window !== 'undefined' ? readLast5() : []
        if (last5.length === 0) return null

        return (
          <div className="rounded-lg border border-gray-200 bg-gray-50 p-4">
            <h4 className="text-sm font-semibold text-gray-900 mb-3">Last 5 Integration Picks</h4>
            <div className="space-y-2">
              {last5.map((doc) => (
                <button
                  key={doc.id}
                  onClick={() => {
                    setSelectedDocument(doc)
                    setDocuments([doc])
                  }}
                  className="w-full text-left px-3 py-2 rounded border border-gray-200 bg-white hover:bg-gray-100 text-sm"
                >
                  {doc.title}
                </button>
              ))}
            </div>
          </div>
        )
      })()}

      <div className="text-left">
        <h2 className="text-2xl font-bold text-gray-900 mb-2">Select Engineering Document</h2>
        <p className="text-gray-600 mb-4">
          Search for documents in your integrated knowledge bases or fetch a document from a URL.
        </p>
        
        {/* Input Mode Toggle */}
        <div className="inline-flex rounded-lg border border-gray-200 bg-gray-50 p-1">
          <button
            onClick={() => setInputMode('search')}
            className={`px-4 py-2 rounded-md text-sm font-medium transition-colors ${
              inputMode === 'search'
                ? 'bg-white text-gray-900 shadow-sm'
                : 'text-gray-600 hover:text-gray-900'
            }`}
          >
            <MagnifyingGlassIcon className="h-4 w-4 inline mr-2" />
            Search Documents
          </button>
          <button
            onClick={() => setInputMode('url')}
            className={`px-4 py-2 rounded-md text-sm font-medium transition-colors ${
              inputMode === 'url'
                ? 'bg-white text-gray-900 shadow-sm'
                : 'text-gray-600 hover:text-gray-900'
            }`}
          >
            <LinkIcon className="h-4 w-4 inline mr-2" />
            Fetch by URL
          </button>
        </div>
      </div>

      {/* Search/URL Input */}
      <div className="mb-6">
        {inputMode === 'search' ? (
          <div ref={searchRef} className="relative">
            <form onSubmit={handleSearch} className="flex gap-2">
              <div className="flex-1 relative">
                <MagnifyingGlassIcon className="absolute left-3 top-1/2 transform -translate-y-1/2 h-5 w-5 text-gray-400" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={handleSearchChange}
                  onFocus={() => searchQuery.length >= 2 && setShowSuggestions(true)}
                  placeholder="Search documents with autocomplete..."
                  className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                />
              </div>
              <button
                type="submit"
                disabled={loading}
                className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50"
              >
                {loading ? 'Searching...' : 'Search'}
              </button>
            </form>
            
            {/* Autocomplete Suggestions */}
            {showSuggestions && suggestions.length > 0 && (
              <div className="absolute z-10 w-full mt-1 bg-white border border-gray-200 rounded-lg shadow-lg max-h-60 overflow-y-auto">
                {suggestions.map((suggestion) => (
                  <div
                    key={suggestion.id}
                    onClick={() => handleSuggestionClick(suggestion)}
                    className="px-4 py-3 hover:bg-gray-50 cursor-pointer border-b border-gray-100 last:border-b-0"
                  >
                    <div className="flex items-start justify-between">
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 mb-1">
                          <DocumentIcon className="h-4 w-4 text-gray-400 flex-shrink-0" />
                          <h4 className="font-medium text-gray-900 truncate">{suggestion.title}</h4>
                        </div>
                        <p className="text-sm text-gray-600 line-clamp-1">{suggestion.preview}</p>
                        <div className="flex items-center gap-2 mt-1">
                          <span className="text-xs text-gray-500">{suggestion.source_type}</span>
                          {suggestion.tags && suggestion.tags.length > 0 && (
                            <div className="flex gap-1">
                              {suggestion.tags.slice(0, 2).map((tag, index) => (
                                <span key={index} className="px-1.5 py-0.5 bg-gray-100 text-gray-600 text-xs rounded">
                                  {tag}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : (
          <form onSubmit={handleUrlSubmit} className="flex gap-2">
            <div className="flex-1 relative">
              <LinkIcon className="absolute left-3 top-1/2 transform -translate-y-1/2 h-5 w-5 text-gray-400" />
              <input
                type="url"
                value={urlInput}
                onChange={(e) => setUrlInput(e.target.value)}
                placeholder="Enter document URL (e.g., https://example.com/doc.md)"
                className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
              />
            </div>
            <button
              type="submit"
              disabled={urlLoading || !urlInput.trim()}
              className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50"
            >
              {urlLoading ? 'Fetching...' : 'Fetch'}
            </button>
          </form>
        )}
      </div>

      {error && (
        <div className="mb-4 bg-yellow-50 border border-yellow-200 rounded-lg p-4">
          <div className="flex">
            <ServerIcon className="h-5 w-5 text-yellow-400 mr-2" />
            <div>
              <h3 className="text-sm font-medium text-yellow-800">Connection Notice</h3>
              <p className="text-sm text-yellow-700 mt-1">{error}</p>
            </div>
          </div>
        </div>
      )}

      {/* Documents List */}
      <div className="grid gap-4 mb-6">
        {documents.map((doc) => (
          <div
            key={doc.id}
            onClick={() => handleDocumentSelect(doc)}
            className={`card cursor-pointer transition-all ${
              selectedDocument?.id === doc.id
                ? 'ring-2 ring-primary-500 bg-primary-50'
                : 'hover:shadow-md'
            }`}
          >
            <div className="card-body">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center gap-2 mb-2">
                    <DocumentIcon className="h-5 w-5 text-gray-400" />
                    <h3 className="font-medium text-gray-900">{doc.title}</h3>
                    {doc.security_relevant && (
                      <span className="px-2 py-1 bg-green-100 text-green-800 text-xs rounded-full">
                        Security Relevant
                      </span>
                    )}
                  </div>
                  
                  <p className="text-sm text-gray-600 mb-2 line-clamp-2">
                    {doc.content}
                  </p>
                  
                  <div className="flex items-center gap-4 text-xs text-gray-500">
                    <span className="flex items-center gap-1">
                      <ServerIcon className="h-4 w-4" />
                      {doc.source_type}
                    </span>
                    {doc.last_modified && (
                      <span>Modified: {formatToLocalDate(doc.last_modified)}</span>
                    )}
                    {doc.tags && doc.tags.length > 0 && (
                      <div className="flex gap-1">
                        {doc.tags.slice(0, 3).map((tag, index) => (
                          <span key={index} className="px-2 py-1 bg-gray-100 text-gray-600 rounded">
                            {tag}
                          </span>
                        ))}
                        {doc.tags.length > 3 && (
                          <span className="px-2 py-1 bg-gray-100 text-gray-600 rounded">
                            +{doc.tags.length - 3}
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                </div>
                
                <div className="ml-4">
                  <div className={`w-4 h-4 rounded-full border-2 ${
                    selectedDocument?.id === doc.id
                      ? 'bg-primary-600 border-primary-600'
                      : 'border-gray-300'
                  }`} />
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {documents.length === 0 && !loading && (
        <div className="text-left py-12">
          <ServerIcon className="h-8 w-8 text-gray-400 mx-auto mb-3" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">No documents found</h3>
          <p className="text-gray-600">
            Try adjusting your search or connect to your integrations.
          </p>
        </div>
      )}

      {/* Action Buttons */}
      {selectedDocument && (
        <div className="flex justify-center">
          <button
            onClick={handleUseDocument}
            className="px-6 py-3 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
          >
            Use This Document for Analysis
          </button>
        </div>
      )}
    </div>
  )
}
