'use client'

import { useState, useCallback, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useDropzone } from 'react-dropzone'
import {
  CloudArrowUpIcon,
  MagnifyingGlassIcon,
  LinkIcon,
  ArrowRightIcon,
  ArrowLeftIcon,
} from '@heroicons/react/24/outline'
import { Document } from '@/types'
import { apiClient } from '@/lib/apiClient'

interface DocumentWorkflowProps {
  onDocumentReady: (document: Document) => void
  onAnalysisStarted?: (analysis: { analysis_id: string; status: string; message: string }) => void
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
  /** When true, idle-mode options switch inline mode instead of navigating to /upload, /search, /fetch */
  inlineMode?: boolean
  /** Initial mode when inlineMode is true (e.g. from /documents?mode=upload) */
  initialMode?: FlowMode
}

type FlowMode = 'upload' | 'search' | 'fetch' | 'idle'

type RecentDoc = {
  id: string
  title: string
  content?: string
  source_type?: string
  source_url?: string
  last_modified?: string
  tags?: string[]
  metadata?: Record<string, unknown>
}

const LAST5_KEY = 'last5_integrations'

function readLast5(): RecentDoc[] {
  try {
    const raw = localStorage.getItem(LAST5_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

function writeLast5(docs: RecentDoc[]) {
  try {
    localStorage.setItem(LAST5_KEY, JSON.stringify(docs.slice(0, 5)))
  } catch {
    /* ignore */
  }
}

async function hydrateKnowledgeDoc(doc: RecentDoc): Promise<RecentDoc> {
  const source = (doc.source_type || '').toLowerCase()
  let url = (doc.source_url || '').trim()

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
        'This document has no content loaded and no source URL to fetch. Paste its URL, or reindex the integration.'
      )
    }
    return { ...doc, content: body }
  }

  const response = await apiClient('/api/integrations/fetch-document-by-url', {
    method: 'POST',
    body: JSON.stringify({ url }),
  })
  if (!response.ok) {
    const fallback = (doc.content || '').trim()
    if (fallback) return { ...doc, content: doc.content || '' }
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
    if (fallback) return { ...doc, content: doc.content || '' }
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

function toDocument(full: RecentDoc, auto_analysis?: Document['auto_analysis']): Document {
  const body = full.content || ''
  return {
    id: full.id,
    filename: full.title,
    document_type: 'markdown',
    uploaded_at: full.last_modified || new Date().toISOString(),
    size_bytes: body.length,
    status: 'uploaded',
    content: body,
    auto_analysis,
    metadata: {
      source_url: full.source_url,
      source_type: full.source_type,
      tags: full.tags,
      title: full.title,
    },
  }
}

export default function DocumentWorkflow({
  onDocumentReady,
  onAnalysisStarted,
  inlineMode = false,
  initialMode = 'idle',
}: DocumentWorkflowProps) {
  const router = useRouter()
  const [mode, setMode] = useState<FlowMode>(initialMode)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState<RecentDoc[]>([])
  const [urlInput, setUrlInput] = useState('')
  const [last5, setLast5] = useState<RecentDoc[]>([])

  useEffect(() => {
    if (inlineMode && initialMode !== 'idle') {
      setMode(initialMode)
    }
  }, [inlineMode, initialMode])

  useEffect(() => {
    setLast5(readLast5())
  }, [])

  const upsertLast5 = (doc: RecentDoc) => {
    const next = [doc, ...readLast5().filter((d) => d.id !== doc.id)].slice(0, 5)
    writeLast5(next)
    setLast5(next)
  }

  const finishWithDoc = useCallback(
    (document: Document, recent?: RecentDoc) => {
      if (recent) upsertLast5(recent)
      onDocumentReady(document)
    },
    [onDocumentReady]
  )

  const handleUpload = useCallback(
    async (acceptedFiles: File[]) => {
      const file = acceptedFiles[0]
      if (!file) return

      setLoading(true)
      setError(null)

      try {
        const formData = new FormData()
        formData.append('file', file)

        if (file.name.toLowerCase().endsWith('.pdf')) {
          formData.append('document_type', 'pdf')
        } else if (file.name.toLowerCase().endsWith('.md')) {
          formData.append('document_type', 'markdown')
        } else {
          throw new Error('Please upload PDF or Markdown files')
        }

        const response = await apiClient('/api/documents/upload', {
          method: 'POST',
          body: formData,
        })

        if (!response.ok) {
          throw new Error(`Upload failed: ${response.statusText}`)
        }

        const document: Document = await response.json()
        finishWithDoc(document, {
          id: document.id,
          title: document.filename || document.title || file.name,
          content: document.content,
          source_type: 'upload',
          last_modified: document.uploaded_at,
        })
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Upload failed')
      } finally {
        setLoading(false)
      }
    },
    [finishWithDoc]
  )

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop: handleUpload,
    accept: {
      'application/pdf': ['.pdf'],
      'text/markdown': ['.md', '.markdown'],
    },
    maxFiles: 1,
    disabled: loading,
  })

  const handleSearch = async () => {
    if (!searchQuery.trim()) return

    setLoading(true)
    setError(null)

    try {
      const response = await apiClient(
        `/api/integrations/engineering-documents?query=${encodeURIComponent(
          searchQuery.trim()
        )}&limit=10`
      )

      if (response.ok) {
        const data = await response.json()
        const documents: RecentDoc[] = (data.results || []).map((doc: any) => ({
          id: doc.id,
          title: doc.title || 'Unknown Document',
          content: doc.content || '',
          source_type: doc.source_type || doc.document_type,
          source_url: doc.source_url,
          last_modified: doc.last_modified,
          tags: doc.tags,
          metadata: doc.metadata,
        }))
        setSearchResults(documents)
      } else {
        setError('Search failed. Please try again.')
      }
    } catch {
      setError('Network error. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  const handleKnowledgeSelect = async (doc: RecentDoc) => {
    setLoading(true)
    setError(null)
    try {
      const full = await hydrateKnowledgeDoc(doc)
      finishWithDoc(toDocument(full), full)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load document')
    } finally {
      setLoading(false)
    }
  }

  const handleFetchFromUrl = async () => {
    if (!urlInput.trim()) {
      setError('Please enter a URL')
      return
    }

    setLoading(true)
    setError(null)

    try {
      const response = await apiClient('/api/integrations/fetch-document-by-url', {
        method: 'POST',
        body: JSON.stringify({ url: urlInput.trim() }),
      })

      if (!response.ok) {
        throw new Error(`Fetch failed: ${response.statusText}`)
      }

      const data = await response.json()
      if (!data.document) {
        throw new Error('Invalid response from server')
      }

      const document: Document = {
        ...data.document,
        auto_analysis: data.auto_analysis ?? data.document.auto_analysis,
      }

      if (data.auto_analysis?.started && onAnalysisStarted) {
        onAnalysisStarted(data.auto_analysis)
      }

      finishWithDoc(document, {
        id: document.id,
        title: document.title || document.filename || 'Fetched document',
        content: document.content,
        source_type: document.metadata?.source_type || document.document_type,
        source_url: document.source_url || document.metadata?.source_url,
        last_modified: document.uploaded_at || document.last_modified,
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Fetch failed')
    } finally {
      setLoading(false)
    }
  }

  const BackButton = () => (
    <button
      onClick={() => setMode('idle')}
      className="inline-flex items-center gap-1.5 text-xs text-fg-muted hover:text-fg transition-colors mb-4"
    >
      <ArrowLeftIcon className="w-3.5 h-3.5" />
      Back to options
    </button>
  )

  const ErrorBanner = () =>
    error ? (
      <div className="mt-3 px-3 py-2 rounded border border-[rgb(var(--bad)/0.3)] bg-[rgb(var(--bad)/0.1)]">
        <p className="text-xs text-[rgb(var(--bad))]">{error}</p>
      </div>
    ) : null

  if (mode === 'idle') {
    const Option = ({
      icon: Icon,
      title,
      description,
      onClick,
    }: {
      icon: typeof CloudArrowUpIcon
      title: string
      description: string
      onClick: () => void
    }) => (
      <button
        onClick={onClick}
        className="group flex flex-col items-start text-left p-4 rounded border border-border bg-panel hover:border-accent hover:bg-panel-2 transition-colors"
      >
        <div className="w-8 h-8 rounded border border-border bg-panel-2 inline-flex items-center justify-center mb-3 group-hover:border-accent group-hover:text-accent transition-colors">
          <Icon className="w-4 h-4" />
        </div>
        <h3 className="text-sm font-semibold text-fg">{title}</h3>
        <p className="text-xs text-fg-muted mt-0.5 leading-relaxed">{description}</p>
        <p className="text-2xs text-fg-subtle mt-2 uppercase tracking-wider">
          Analysis starts automatically
        </p>
      </button>
    )

    return (
      <div className="p-5">
        <div className="mb-5">
          <h2 className="text-sm font-semibold text-fg">Start a security review</h2>
          <p className="text-xs text-fg-muted mt-0.5">
            Upload a file, search the knowledge base, or paste a document link.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <Option
            icon={CloudArrowUpIcon}
            title="Upload"
            description="PDF or Markdown from your machine."
            onClick={() =>
              inlineMode ? setMode('upload') : router.push('/documents?mode=upload')
            }
          />
          <Option
            icon={MagnifyingGlassIcon}
            title="Search KB"
            description="Find a document in your integrated knowledge bases."
            onClick={() =>
              inlineMode ? setMode('search') : router.push('/documents?mode=search')
            }
          />
          <Option
            icon={LinkIcon}
            title="Doc link"
            description="Paste a Confluence, Notion, GDocs, or web URL."
            onClick={() => (inlineMode ? setMode('fetch') : router.push('/documents?mode=fetch'))}
          />
        </div>

        {last5.length > 0 && (
          <div className="mt-6">
            <div className="nav-section-label mb-2">Recent</div>
            <div className="flex flex-wrap gap-1.5">
              {last5.map((doc) => (
                <button
                  key={doc.id}
                  onClick={() => void handleKnowledgeSelect(doc)}
                  disabled={loading}
                  className="text-2xs px-2 py-1 rounded border border-border bg-panel hover:bg-panel-2 hover:border-border-strong text-fg-muted hover:text-fg transition-colors truncate max-w-[220px] disabled:opacity-50"
                  title={doc.title}
                >
                  {doc.title}
                </button>
              ))}
            </div>
          </div>
        )}

        {loading && (
          <div className="flex items-center justify-center gap-2 py-4 text-xs text-fg-muted">
            <div className="w-3.5 h-3.5 rounded-full border-2 border-border border-t-accent animate-spin" />
            Preparing document…
          </div>
        )}
        <ErrorBanner />
      </div>
    )
  }

  if (mode === 'upload') {
    return (
      <div className="p-5">
        <BackButton />

        <div
          {...getRootProps()}
          className={`w-full p-8 rounded border border-dashed text-center cursor-pointer transition-colors ${
            isDragActive
              ? 'border-accent bg-[rgb(var(--accent)/0.08)]'
              : loading
                ? 'border-border bg-panel-2 cursor-not-allowed'
                : 'border-border bg-panel hover:border-border-strong'
          }`}
        >
          <input {...getInputProps()} />

          {loading ? (
            <div className="space-y-3">
              <div className="mx-auto w-8 h-8 rounded-full border-2 border-border border-t-accent animate-spin" />
              <p className="text-sm text-fg">Uploading document…</p>
              <p className="text-xs text-fg-subtle">Analysis will start automatically</p>
            </div>
          ) : (
            <div className="space-y-2">
              <CloudArrowUpIcon className="w-8 h-8 mx-auto text-fg-muted" />
              <h3 className="text-sm font-semibold text-fg">
                {isDragActive ? 'Drop your document here' : 'Upload for security analysis'}
              </h3>
              <p className="text-xs text-fg-muted">Drag and drop or click to browse</p>
              <p className="text-2xs text-fg-subtle">
                PDF and Markdown files · analysis starts automatically
              </p>
            </div>
          )}
        </div>

        <ErrorBanner />
      </div>
    )
  }

  if (mode === 'search') {
    return (
      <div className="p-5">
        <BackButton />

        <div className="mb-4">
          <h2 className="text-sm font-semibold text-fg">Search knowledge base</h2>
          <p className="text-xs text-fg-muted mt-0.5">
            Search integrated engineering documents, then pick one to analyze.
          </p>
        </div>

        <div className="relative">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
            placeholder="Search indexed documents…"
            className="input pr-10"
          />
          <button
            onClick={handleSearch}
            disabled={loading || !searchQuery.trim()}
            aria-label="Search"
            className="absolute right-1 top-1/2 -translate-y-1/2 h-7 w-7 inline-flex items-center justify-center rounded text-fg-muted hover:text-fg hover:bg-panel-2 disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-fg-muted transition-colors"
          >
            <MagnifyingGlassIcon className="w-4 h-4" />
          </button>
        </div>

        {loading && (
          <div className="flex items-center justify-center gap-2 py-6 text-xs text-fg-muted">
            <div className="w-3.5 h-3.5 rounded-full border-2 border-border border-t-accent animate-spin" />
            Working…
          </div>
        )}

        {searchResults.length > 0 && !loading && (
          <div className="mt-4 space-y-1.5 max-h-96 overflow-y-auto">
            {searchResults.map((doc) => (
              <button
                key={doc.id}
                onClick={() => void handleKnowledgeSelect(doc)}
                className="w-full text-left p-3 rounded border border-border bg-panel hover:bg-panel-2 hover:border-border-strong transition-colors"
              >
                <h4 className="text-sm font-medium text-fg">{doc.title}</h4>
                <p className="text-xs text-fg-muted truncate mt-0.5">
                  {(doc.content || '').substring(0, 120)}
                  {(doc.content || '').length > 120 ? '…' : ''}
                </p>
              </button>
            ))}
          </div>
        )}

        <ErrorBanner />
      </div>
    )
  }

  if (mode === 'fetch') {
    return (
      <div className="p-5">
        <BackButton />

        <div className="mb-4">
          <h2 className="text-sm font-semibold text-fg">Fetch from document link</h2>
          <p className="text-xs text-fg-muted mt-0.5">
            Paste a URL to import and analyze. Security analysis starts automatically after
            fetching.
          </p>
        </div>

        <div className="relative">
          <input
            type="url"
            value={urlInput}
            onChange={(e) => setUrlInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleFetchFromUrl()}
            placeholder="https://…"
            className="input pr-10"
          />
          <button
            onClick={handleFetchFromUrl}
            disabled={loading || !urlInput.trim()}
            aria-label="Fetch"
            className="absolute right-1 top-1/2 -translate-y-1/2 h-7 w-7 inline-flex items-center justify-center rounded text-fg-muted hover:text-fg hover:bg-panel-2 disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-fg-muted transition-colors"
          >
            <ArrowRightIcon className="w-4 h-4" />
          </button>
        </div>

        {loading && (
          <div className="flex items-center justify-center gap-2 py-6 text-xs text-fg-muted">
            <div className="w-3.5 h-3.5 rounded-full border-2 border-border border-t-accent animate-spin" />
            Fetching document…
          </div>
        )}

        <ErrorBanner />
      </div>
    )
  }

  return null
}
