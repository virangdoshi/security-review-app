'use client'

import { useState, useEffect, useRef } from 'react'
import {
  DocumentIcon,
  MagnifyingGlassIcon,
  ServerIcon,
  LinkIcon,
  CheckIcon,
} from '@heroicons/react/24/outline'
import { formatToLocalDate } from '../lib/dateUtils'
import { apiClient } from '../lib/apiClient'
import { Document } from '@/types'

interface KnowledgeDocument {
  id: string
  title: string
  content?: string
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

const LAST5_KEY = 'last5_integrations'

export default function IntegrationsDocumentSelector({
  onDocumentSelected,
}: IntegrationsDocumentSelectorProps) {
  const [documents, setDocuments] = useState<KnowledgeDocument[]>([])
  const [loading, setLoading] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedDocument, setSelectedDocument] = useState<KnowledgeDocument | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [suggestions, setSuggestions] = useState<KnowledgeDocument[]>([])
  const [showSuggestions, setShowSuggestions] = useState(false)
  const [urlInput, setUrlInput] = useState('')
  const [urlLoading, setUrlLoading] = useState(false)
  const [inputMode, setInputMode] = useState<'search' | 'url'>('search')
  const [last5, setLast5] = useState<KnowledgeDocument[]>([])
  const searchRef = useRef<HTMLDivElement>(null)

  const readLast5 = (): KnowledgeDocument[] => {
    try {
      const raw = localStorage.getItem(LAST5_KEY)
      if (!raw) return []
      const parsed = JSON.parse(raw)
      return Array.isArray(parsed) ? parsed : []
    } catch {
      return []
    }
  }

  const writeLast5 = (docs: KnowledgeDocument[]) => {
    try {
      localStorage.setItem(LAST5_KEY, JSON.stringify(docs.slice(0, 5)))
    } catch {
      return
    }
  }

  const upsertLast5 = (doc: KnowledgeDocument) => {
    const current = readLast5()
    const next = [doc, ...current.filter((d) => d.id !== doc.id)].slice(0, 5)
    writeLast5(next)
    setLast5(next)
  }

  const fetchSuggestions = async (query: string) => {
    if (query.length < 2) {
      setSuggestions([])
      setShowSuggestions(false)
      return
    }

    try {
      const response = await apiClient(
        `/api/integrations/document-suggestions?query=${encodeURIComponent(query)}&limit=8`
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
      const response = await apiClient('/api/fetch-document-by-url', {
        method: 'POST',
        body: JSON.stringify({ url }),
      })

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
          metadata: data.document.metadata,
        }

        setSelectedDocument(urlDoc)
        setDocuments([urlDoc])
        upsertLast5(urlDoc)
        setUrlInput('')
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
      const response = await apiClient(
        `/api/integrations/engineering-documents${
          query ? `?query=${encodeURIComponent(query)}` : ''
        }`
      )

      if (!response.ok) {
        throw new Error(`Failed to fetch documents: ${response.status}`)
      }

      const data = await response.json()
      setDocuments(
        (data.results || []).map((r: KnowledgeDocument) => ({
          ...r,
          content: r.content || '',
          tags: r.tags || [],
        }))
      )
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
    setLast5(readLast5())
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

  const hydrateDocumentContent = async (
    doc: KnowledgeDocument
  ): Promise<KnowledgeDocument> => {
    const source = (doc.source_type || '').toLowerCase()
    let url = (doc.source_url || '').trim()
    // Always prefer a notion.so page-id URL for Notion. Share links on
    // app.notion.com must not be fetched over raw HTTP (CSP headers blow up).
    if (source.includes('notion') && doc.id) {
      const raw = String(doc.id).replace(/-/g, '')
      if (/^[0-9a-fA-F]{32}$/.test(raw)) {
        url = `https://www.notion.so/${raw}`
      }
    }
    const needsFullFetch =
      Boolean(url) &&
      (source.includes('notion') ||
        source.includes('confluence') ||
        !(doc.content || '').trim())

    if (!needsFullFetch) {
      const body = doc.content || ''
      if (!body.trim()) {
        throw new Error(
          'This document has no content loaded and no source URL to fetch. Paste its Notion URL, or reindex the integration.'
        )
      }
      return { ...doc, content: body }
    }

    const response = await apiClient('/api/fetch-document-by-url', {
      method: 'POST',
      body: JSON.stringify({ url }),
    })
    if (!response.ok) {
      // Fall back to search snippet if full fetch fails but we have something
      const fallback = (doc.content || '').trim()
      if (fallback) {
        return { ...doc, content: doc.content || '' }
      }
      let detail = `Failed to load full document: ${response.status}`
      try {
        const errBody = await response.json()
        const fromDetail =
          typeof errBody?.detail === 'string'
            ? errBody.detail
            : typeof errBody?.error?.message === 'string'
              ? errBody.error.message
              : null
        if (fromDetail?.trim()) detail = fromDetail
      } catch {
        /* ignore */
      }
      throw new Error(detail)
    }
    const data = await response.json()
    const full = data.document
    if (!full?.content) {
      const fallback = (doc.content || '').trim()
      if (fallback) {
        return { ...doc, content: doc.content || '' }
      }
      throw new Error('Document fetch succeeded but returned empty content.')
    }
    return {
      ...doc,
      id: full.id || doc.id,
      title: full.title || doc.title,
      content: full.content,
      source_type: full.source_type || doc.source_type,
      source_url: full.source_url || url || doc.source_url,
      last_modified: full.last_modified || doc.last_modified,
      tags: full.tags || doc.tags,
      metadata: full.metadata || doc.metadata,
    }
  }

  const handleDocumentSelect = (integrationsDoc: KnowledgeDocument) => {
    setSelectedDocument(integrationsDoc)
    upsertLast5(integrationsDoc)
  }

  const handleUseDocument = async () => {
    if (!selectedDocument) return

    setError(null)
    setLoading(true)
    try {
      const fullDoc = await hydrateDocumentContent(selectedDocument)
      upsertLast5(fullDoc)
      setSelectedDocument(fullDoc)

      const body = fullDoc.content || ''
      const document: Document = {
        id: fullDoc.id,
        filename: fullDoc.title,
        document_type: 'markdown',
        uploaded_at: fullDoc.last_modified || new Date().toISOString(),
        size_bytes: body.length,
        status: 'uploaded',
        content: body,
        metadata: {
          source_url: fullDoc.source_url,
          source_type: fullDoc.source_type,
          tags: fullDoc.tags,
        },
      }

      onDocumentSelected(document)
    } catch (err) {
      console.error('Failed to prepare document for analysis:', err)
      setError(err instanceof Error ? err.message : 'Failed to load document content')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="p-5 space-y-5">
      {last5.length > 0 && (
        <div>
          <div className="nav-section-label mb-2">Last 5 integration picks</div>
          <div className="flex flex-wrap gap-1.5">
            {last5.map((doc) => (
              <button
                key={doc.id}
                onClick={() => {
                  setSelectedDocument(doc)
                  setDocuments([doc])
                }}
                className="text-2xs px-2 py-1 rounded border border-border bg-panel hover:bg-panel-2 hover:border-border-strong text-fg-muted hover:text-fg transition-colors truncate max-w-[220px]"
                title={doc.title}
              >
                {doc.title}
              </button>
            ))}
          </div>
        </div>
      )}

      <div>
        <h2 className="text-sm font-semibold text-fg">Select engineering document</h2>
        <p className="text-xs text-fg-muted mt-0.5">
          Search your integrated knowledge bases or fetch a document from a URL.
        </p>
      </div>

      <div className="flex items-center gap-1 p-0.5 rounded border border-border bg-panel-2 w-fit">
        <button
          onClick={() => setInputMode('search')}
          className={`px-3 h-7 rounded text-xs font-medium inline-flex items-center gap-1.5 transition-colors ${
            inputMode === 'search'
              ? 'bg-panel text-fg shadow-sm'
              : 'text-fg-muted hover:text-fg'
          }`}
        >
          <MagnifyingGlassIcon className="w-3.5 h-3.5" />
          Search
        </button>
        <button
          onClick={() => setInputMode('url')}
          className={`px-3 h-7 rounded text-xs font-medium inline-flex items-center gap-1.5 transition-colors ${
            inputMode === 'url' ? 'bg-panel text-fg shadow-sm' : 'text-fg-muted hover:text-fg'
          }`}
        >
          <LinkIcon className="w-3.5 h-3.5" />
          Fetch by URL
        </button>
      </div>

      {inputMode === 'search' ? (
        <div ref={searchRef} className="relative">
          <form onSubmit={handleSearch} className="flex gap-2">
            <div className="flex-1 relative">
              <MagnifyingGlassIcon className="absolute left-2.5 top-1/2 -translate-y-1/2 w-4 h-4 text-fg-subtle" />
              <input
                type="text"
                value={searchQuery}
                onChange={handleSearchChange}
                onFocus={() => searchQuery.length >= 2 && setShowSuggestions(true)}
                placeholder="Search documents with autocomplete…"
                className="input pl-8"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="btn btn-primary"
            >
              {loading ? 'Searching…' : 'Search'}
            </button>
          </form>

          {showSuggestions && suggestions.length > 0 && (
            <div className="absolute z-10 w-full mt-1 panel shadow-pop max-h-72 overflow-y-auto">
              {suggestions.map((suggestion) => (
                <button
                  key={suggestion.id}
                  onClick={() => handleSuggestionClick(suggestion)}
                  className="w-full text-left px-3 py-2 border-b border-border last:border-b-0 hover:bg-panel-2 transition-colors"
                >
                  <div className="flex items-start gap-2">
                    <DocumentIcon className="w-4 h-4 text-fg-subtle flex-shrink-0 mt-0.5" />
                    <div className="min-w-0 flex-1">
                      <h4 className="text-sm font-medium text-fg truncate">{suggestion.title}</h4>
                      <p className="text-xs text-fg-muted truncate mt-0.5">
                        {suggestion.preview}
                      </p>
                      <div className="flex items-center gap-2 mt-1">
                        <span className="text-2xs text-fg-subtle uppercase tracking-wider">
                          {suggestion.source_type}
                        </span>
                        {suggestion.tags?.slice(0, 2).map((tag, i) => (
                          <span
                            key={i}
                            className="text-2xs px-1.5 py-0.5 rounded bg-panel-2 border border-border text-fg-muted"
                          >
                            {tag}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      ) : (
        <form onSubmit={handleUrlSubmit} className="flex gap-2">
          <div className="flex-1 relative">
            <LinkIcon className="absolute left-2.5 top-1/2 -translate-y-1/2 w-4 h-4 text-fg-subtle" />
            <input
              type="url"
              value={urlInput}
              onChange={(e) => setUrlInput(e.target.value)}
              placeholder="https://…"
              className="input pl-8"
            />
          </div>
          <button
            type="submit"
            disabled={urlLoading || !urlInput.trim()}
            className="btn btn-primary"
          >
            {urlLoading ? 'Fetching…' : 'Fetch'}
          </button>
        </form>
      )}

      {error && (
        <div className="px-3 py-2 rounded border border-[rgb(var(--warn)/0.3)] bg-[rgb(var(--warn)/0.08)] flex items-start gap-2">
          <ServerIcon className="w-4 h-4 text-[rgb(var(--warn))] flex-shrink-0 mt-0.5" />
          <div>
            <h3 className="text-xs font-semibold text-[rgb(var(--warn))]">Connection notice</h3>
            <p className="text-xs text-fg-muted mt-0.5">{error}</p>
          </div>
        </div>
      )}

      <div className="space-y-1.5">
        {documents.map((doc) => {
          const active = selectedDocument?.id === doc.id
          return (
            <button
              key={doc.id}
              onClick={() => handleDocumentSelect(doc)}
              className={`w-full text-left p-3 rounded border transition-colors ${
                active
                  ? 'border-accent bg-[rgb(var(--accent)/0.08)]'
                  : 'border-border bg-panel hover:bg-panel-2 hover:border-border-strong'
              }`}
            >
              <div className="flex items-start gap-3">
                <DocumentIcon className="w-4 h-4 text-fg-subtle flex-shrink-0 mt-0.5" />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="text-sm font-medium text-fg truncate">{doc.title}</h3>
                    {doc.security_relevant && (
                      <span className="badge bg-[rgb(var(--ok)/0.12)] text-[rgb(var(--ok))] border-[rgb(var(--ok)/0.3)]">
                        Security relevant
                      </span>
                    )}
                  </div>

                  <p className="text-xs text-fg-muted mt-1 line-clamp-2">
                    {doc.content || doc.preview || 'Content loads when you start analysis.'}
                  </p>

                  <div className="flex items-center gap-3 text-2xs text-fg-subtle mt-1.5">
                    <span className="inline-flex items-center gap-1 uppercase tracking-wider">
                      <ServerIcon className="w-3 h-3" />
                      {doc.source_type}
                    </span>
                    {doc.last_modified && (
                      <span>Modified {formatToLocalDate(doc.last_modified)}</span>
                    )}
                    {doc.tags && doc.tags.length > 0 && (
                      <div className="flex gap-1 flex-wrap">
                        {doc.tags.slice(0, 3).map((tag, index) => (
                          <span
                            key={index}
                            className="px-1.5 py-0.5 rounded bg-panel-2 border border-border"
                          >
                            {tag}
                          </span>
                        ))}
                        {doc.tags.length > 3 && (
                          <span className="px-1.5 py-0.5 rounded bg-panel-2 border border-border">
                            +{doc.tags.length - 3}
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                </div>

                <div
                  className={`w-4 h-4 rounded-full border-2 flex-shrink-0 inline-flex items-center justify-center ${
                    active
                      ? 'bg-accent border-accent text-white'
                      : 'border-border'
                  }`}
                >
                  {active && <CheckIcon className="w-2.5 h-2.5" />}
                </div>
              </div>
            </button>
          )
        })}
      </div>

      {documents.length === 0 && !loading && (
        <div className="text-center py-8 text-fg-muted">
          <ServerIcon className="w-8 h-8 mx-auto mb-2 text-fg-subtle" />
          <h3 className="text-sm font-medium text-fg">No documents found</h3>
          <p className="text-xs mt-1">Try adjusting your search or connect an integration.</p>
        </div>
      )}

      {selectedDocument && (
        <div className="flex justify-end pt-1">
          <button
            onClick={handleUseDocument}
            disabled={loading}
            className="btn btn-primary disabled:opacity-50"
          >
            {loading ? 'Loading document…' : 'Use this document for analysis'}
          </button>
        </div>
      )}
    </div>
  )
}
