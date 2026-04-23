'use client'

import { useState, useCallback, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useDropzone } from 'react-dropzone'
import {
  CloudArrowUpIcon,
  MagnifyingGlassIcon,
  ArrowRightIcon,
  ArrowLeftIcon,
} from '@heroicons/react/24/outline'
import { Document } from '@/types'
import { apiUrl } from '@/lib/apiBase'
import { getAuthHeadersAsync } from '@/lib/authHeaders'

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
  const [searchResults, setSearchResults] = useState<Document[]>([])
  const [urlInput, setUrlInput] = useState('')

  useEffect(() => {
    if (inlineMode && initialMode !== 'idle') {
      setMode(initialMode)
    }
  }, [inlineMode, initialMode])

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

        const response = await fetch(apiUrl('/api/documents/upload'), {
          method: 'POST',
          body: formData,
        })

        if (!response.ok) {
          throw new Error(`Upload failed: ${response.statusText}`)
        }

        const document: Document = await response.json()
        onDocumentReady(document)
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Upload failed')
      } finally {
        setLoading(false)
      }
    },
    [onDocumentReady]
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
      const response = await fetch(
        apiUrl(
          `/api/integrations/engineering-documents?query=${encodeURIComponent(
            searchQuery.trim()
          )}&limit=10`
        ),
        { headers: await getAuthHeadersAsync() }
      )

      if (response.ok) {
        const data = await response.json()
        const documents: Document[] = (data.results || []).map((doc: any) => ({
          id: doc.id,
          filename: doc.title || 'Unknown Document',
          document_type: doc.document_type || 'document',
          content: doc.content || '',
          uploaded_at: doc.last_modified || new Date().toISOString(),
          size_bytes: doc.content?.length || 0,
          status: 'processed',
          metadata: {
            source_url: doc.source_url,
            source_type: doc.source_type,
            title: doc.title,
          },
        }))
        setSearchResults(documents)
      } else {
        setError('Search failed. Please try again.')
      }
    } catch (err) {
      setError('Network error. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  const handleDocumentSelect = (document: Document) => {
    onDocumentReady(document)
  }

  const handleFetchFromUrl = async () => {
    if (!urlInput.trim()) {
      setError('Please enter a URL')
      return
    }

    setLoading(true)
    setError(null)

    try {
      const response = await fetch(apiUrl('/api/integrations/fetch-document-by-url'), {
        method: 'POST',
        headers: await getAuthHeadersAsync(),
        body: JSON.stringify({ url: urlInput.trim() }),
      })

      if (!response.ok) {
        throw new Error(`Fetch failed: ${response.statusText}`)
      }

      const data = await response.json()
      if (data.document) {
        const document: Document = {
          ...data.document,
          auto_analysis: data.auto_analysis ?? data.document.auto_analysis,
        }

        if (data.auto_analysis && data.auto_analysis.started && onAnalysisStarted) {
          onAnalysisStarted(data.auto_analysis)
        }

        onDocumentReady(document)
      } else {
        throw new Error('Invalid response from server')
      }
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
            Pick how you want to provide a document. Analysis starts automatically once the document
            is ready.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <Option
            icon={CloudArrowUpIcon}
            title="Upload document"
            description="Upload a PDF or Markdown file from your machine."
            onClick={() =>
              inlineMode ? setMode('upload') : router.push('/documents?mode=upload')
            }
          />
          <Option
            icon={MagnifyingGlassIcon}
            title="Search documents"
            description="Find an existing document in your indexed library."
            onClick={() =>
              inlineMode ? setMode('search') : router.push('/documents?mode=search')
            }
          />
          <Option
            icon={ArrowRightIcon}
            title="Fetch from URL"
            description="Import a document from a Confluence, GDocs, or web URL."
            onClick={() => (inlineMode ? setMode('fetch') : router.push('/documents?mode=fetch'))}
          />
        </div>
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
            Searching…
          </div>
        )}

        {searchResults.length > 0 && (
          <div className="mt-4 space-y-1.5 max-h-96 overflow-y-auto">
            {searchResults.map((doc) => (
              <button
                key={doc.id}
                onClick={() => handleDocumentSelect(doc)}
                className="w-full text-left p-3 rounded border border-border bg-panel hover:bg-panel-2 hover:border-border-strong transition-colors"
              >
                <h4 className="text-sm font-medium text-fg">
                  {doc.metadata?.title || doc.filename}
                </h4>
                <p className="text-xs text-fg-muted truncate mt-0.5">
                  {doc.content?.substring(0, 120)}…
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
          <h2 className="text-sm font-semibold text-fg">Fetch document from URL</h2>
          <p className="text-xs text-fg-muted mt-0.5">
            Paste a URL to import and analyze a document. Security analysis starts automatically
            after fetching.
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
