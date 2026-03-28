'use client'

import { useState, useCallback, useEffect } from 'react'
import { useDropzone } from 'react-dropzone'
import { 
  CloudArrowUpIcon, 
  DocumentIcon, 
  MagnifyingGlassIcon,
  CheckCircleIcon, 
  ExclamationTriangleIcon,
  ArrowRightIcon
} from '@heroicons/react/24/outline'
import { Document } from '@/types'

interface DocumentWorkflowProps {
  onDocumentReady: (document: Document) => void
  onAnalysisStarted?: (analysis: { analysis_id: string; status: string; message: string }) => void
  darkMode?: boolean
  /** When true, idle-mode options switch inline mode instead of navigating to /upload, /search, /fetch */
  inlineMode?: boolean
  /** Initial mode when inlineMode is true (e.g. from /documents?mode=upload) */
  initialMode?: FlowMode
}

type FlowMode = 'upload' | 'search' | 'fetch' | 'idle'

import { useRouter } from 'next/navigation'

export default function DocumentWorkflow({ onDocumentReady, onAnalysisStarted, darkMode = false, inlineMode = false, initialMode = 'idle' }: DocumentWorkflowProps) {
  const [mode, setMode] = useState<FlowMode>(initialMode)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [mounted, setMounted] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState<Document[]>([])
  const [urlInput, setUrlInput] = useState('')
  
  const router = typeof window !== 'undefined' ? require('next/navigation').useRouter() : null

  const apiBaseUrl = process.env.NEXT_PUBLIC_API_URL

  useEffect(() => {
    setMounted(true)
  }, [])

  useEffect(() => {
    if (inlineMode && initialMode !== 'idle') {
      setMode(initialMode)
    }
  }, [inlineMode, initialMode])

  // Each dedicated page handles its own recent items storage

  // Upload handlers
  const handleUpload = useCallback(async (acceptedFiles: File[]) => {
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

      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/documents/upload`, {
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
  }, [onDocumentReady])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop: handleUpload,
    accept: {
      'application/pdf': ['.pdf'],
      'text/markdown': ['.md', '.markdown'],
    },
    maxFiles: 1,
    disabled: loading,
  })

  // Search handlers
  const handleSearch = async () => {
    if (!searchQuery.trim()) return

    setLoading(true)
    setError(null)

    try {
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/integrations/engineering-documents?query=${encodeURIComponent(searchQuery.trim())}&limit=10`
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
            title: doc.title
          }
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
      const response = await fetch(`${apiBaseUrl}/api/integrations/fetch-document-by-url`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          url: urlInput.trim()
        })
      })

      if (!response.ok) {
        throw new Error(`Fetch failed: ${response.statusText}`)
      }

      const data = await response.json()
      if (data.success && data.document) {
        const document: Document = data.document
        
        // Handle auto-started analysis if present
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

  // Recent items are handled by dedicated pages

  if (mode === 'idle') {
    return (
      <div className={`w-full mx-auto p-4 sm:p-6 ${darkMode ? 'bg-gray-800' : 'bg-white'} rounded-lg shadow-lg`}>
        <div className="text-center mb-8">
          <h2 className={`text-2xl font-bold mb-3 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            🛡️ Security Analysis Workspace
          </h2>
          <p className={`text-base ${darkMode ? 'text-gray-400' : 'text-gray-600'} max-w-2xl mx-auto`}>
            Choose how you'd like to provide a document for security review. 
            <span className="font-medium">Your analysis will start automatically</span> once the document is ready.
          </p>
        </div>
        
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 sm:gap-6">
          {/* Upload Option */}
          <button
            onClick={() => inlineMode ? setMode('upload') : router?.push('/documents?mode=upload')}
            className={`p-6 rounded-lg border-2 border-dashed transition-all hover:scale-105 ${
              darkMode 
                ? 'border-gray-600 hover:border-primary-500 bg-gray-700' 
                : 'border-gray-300 hover:border-primary-500 bg-gray-50'
            }`}
          >
            <CloudArrowUpIcon className={`h-8 w-8 mx-auto mb-3 ${darkMode ? 'text-primary-400' : 'text-primary-600'}`} />
            <h3 className={`font-semibold mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              📄 Upload Document
            </h3>
            <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
              Upload PDF or Markdown files
              <br />
              <span className="text-xs opacity-75">→ Analysis starts automatically</span>
            </p>
          </button>

          {/* Search Option */}
          <button
            onClick={() => inlineMode ? setMode('search') : router?.push('/documents?mode=search')}
            className={`p-6 rounded-lg border-2 border-dashed transition-all hover:scale-105 ${
              darkMode 
                ? 'border-gray-600 hover:border-primary-500 bg-gray-700' 
                : 'border-gray-300 hover:border-primary-500 bg-gray-50'
            }`}
          >
            <MagnifyingGlassIcon className={`h-8 w-8 mx-auto mb-3 ${darkMode ? 'text-primary-400' : 'text-primary-600'}`} />
            <h3 className={`font-semibold mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              🔍 Search Documents
            </h3>
            <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
              Find existing documents in your library
              <br />
              <span className="text-xs opacity-75">→ Analysis starts automatically</span>
            </p>
          </button>

          {/* Fetch from URL Option */}
          <button
            onClick={() => inlineMode ? setMode('fetch') : router?.push('/documents?mode=fetch')}
            className={`p-6 rounded-lg border-2 border-dashed transition-all hover:scale-105 ${
              darkMode 
                ? 'border-gray-600 hover:border-primary-500 bg-gray-700' 
                : 'border-gray-300 hover:border-primary-500 bg-gray-50'
            }`}
          >
            <ArrowRightIcon className={`h-8 w-8 mx-auto mb-3 ${darkMode ? 'text-primary-400' : 'text-primary-600'}`} />
            <h3 className={`font-semibold mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              🌐 Fetch from URL
            </h3>
            <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
              Import document from a web URL
              <br />
              <span className="text-xs opacity-75">→ Analysis starts automatically</span>
            </p>
          </button>
        </div>
      </div>
    )
  }

  if (mode === 'upload') {
    return (
      <div className={`w-full mx-auto p-4 sm:p-6 ${darkMode ? 'bg-gray-800' : 'bg-white'} rounded-lg shadow-lg`}>
        <button
          onClick={() => setMode('idle')}
          className={`mb-4 text-sm ${darkMode ? 'text-gray-400 hover:text-gray-300' : 'text-gray-600 hover:text-gray-800'}`}
        >
          ← Back to options
        </button>

        <div
          {...getRootProps()}
          className={`w-full p-8 border-2 border-dashed rounded-lg text-center cursor-pointer transition-all ${
            isDragActive
              ? 'border-primary-500 bg-primary-50 scale-105'
              : loading
              ? 'border-gray-400 bg-gray-50 cursor-not-allowed'
              : 'border-gray-300 hover:border-gray-400'
          }`}
        >
          <input {...getInputProps()} />
          
          {loading ? (
            <div className="space-y-4">
              <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-200 border-t-primary-600 mx-auto"></div>
              <p className={darkMode ? 'text-gray-300' : 'text-gray-600'}>📤 Uploading document...</p>
              <p className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'} mt-2`}>Analysis will start automatically</p>
            </div>
          ) : (
            <div className="space-y-4">
              <CloudArrowUpIcon className={`h-10 w-10 mx-auto ${darkMode ? 'text-gray-400' : 'text-gray-500'}`} />
              <div>
                <h3 className={`font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                {isDragActive ? 'Drop your document here!' : '📁 Upload for Security Analysis'}
              </h3>
              <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} mt-2`}>
                Drag and drop or click to browse
              </p>
              <p className={`text-xs ${darkMode ? 'text-gray-500' : 'text-gray-500'} mt-1`}>
                📄 PDF and Markdown files supported
                <br />
                ⚡ Analysis starts automatically
              </p>
              </div>
            </div>
          )}
        </div>

        {error && (
          <div className={`mt-4 p-3 rounded-lg ${darkMode ? 'bg-red-900/20 border-red-700' : 'bg-red-50 border-red-200'} border`}>
            <p className={`text-sm ${darkMode ? 'text-red-400' : 'text-red-700'}`}>{error}</p>
          </div>
        )}
      </div>
    )
  }

  if (mode === 'search') {
    return (
      <div className={`max-w-2xl mx-auto p-6 ${darkMode ? 'bg-gray-800' : 'bg-white'} rounded-lg shadow-lg`}>
        <button
          onClick={() => setMode('idle')}
          className={`mb-4 text-sm ${darkMode ? 'text-gray-400 hover:text-gray-300' : 'text-gray-600 hover:text-gray-800'}`}
        >
          ← Back to options
        </button>

        <div className="space-y-4">
          <div className="relative">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && handleSearch()}
              placeholder="Search documents..."
              className={`w-full px-4 py-3 pr-12 rounded-lg border focus:outline-none focus:ring-2 focus:ring-primary-500 ${
                darkMode 
                  ? 'bg-gray-700 border-gray-600 text-white placeholder-gray-400' 
                  : 'bg-white border-gray-300 text-gray-900 placeholder-gray-500'
              }`}
            />
            <button
              onClick={handleSearch}
              disabled={loading || !searchQuery.trim()}
              className={`absolute right-2 top-1/2 transform -translate-y-1/2 p-2 rounded-lg ${
                loading || !searchQuery.trim()
                  ? 'opacity-50 cursor-not-allowed'
                  : 'hover:bg-gray-100 dark:hover:bg-gray-600'
              }`}
            >
              <MagnifyingGlassIcon className={`h-5 w-5 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`} />
            </button>
          </div>

          {loading && (
            <div className="flex items-center justify-center py-8">
              <div className="animate-spin rounded-full h-8 w-8 border-4 border-primary-200 border-t-primary-600"></div>
              <span className={`ml-2 ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>Searching...</span>
            </div>
          )}

          {searchResults.length > 0 && (
            <div className="space-y-3 max-h-96 overflow-y-auto">
              {searchResults.map((doc) => (
                <button
                  key={doc.id}
                  onClick={() => handleDocumentSelect(doc)}
                  className={`w-full text-left p-4 rounded-lg border transition-all hover:scale-102 ${
                    darkMode 
                      ? 'bg-gray-700 border-gray-600 hover:bg-gray-600 text-gray-100' 
                      : 'bg-gray-50 border-gray-200 hover:bg-white text-gray-900'
                  }`}
                >
                  <h4 className={`font-medium mb-1 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    {doc.metadata?.title || doc.filename}
                  </h4>
                  <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} truncate`}>
                    {doc.content?.substring(0, 100)}...
                  </p>
                </button>
              ))}
            </div>
          )}

          {error && (
            <div className={`p-3 rounded-lg ${darkMode ? 'bg-red-900/20 border-red-700' : 'bg-red-50 border-red-200'} border`}>
              <p className={`text-sm ${darkMode ? 'text-red-400' : 'text-red-700'}`}>{error}</p>
            </div>
          )}
        </div>
      </div>
    )
  }

  if (mode === 'fetch') {
    return (
      <div className={`w-full mx-auto p-4 sm:p-6 ${darkMode ? 'bg-gray-800' : 'bg-white'} rounded-lg shadow-lg`}>
        <button
          onClick={() => setMode('idle')}
          className={`mb-4 text-sm ${darkMode ? 'text-gray-400 hover:text-gray-300' : 'text-gray-600 hover:text-gray-800'}`}
        >
          ← Back to options
        </button>

        <div className="text-center mb-6">
          <h2 className={`text-xl font-bold mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            🌐 Fetch Document from URL
          </h2>
          <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
            Enter a URL to fetch and analyze a document. 
            <span className="font-medium">Security analysis will start automatically</span> after fetching.
          </p>
        </div>

        <div className="space-y-4">
          <div className="relative">
            <input
              type="url"
              value={urlInput}
              onChange={(e) => setUrlInput(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && handleFetchFromUrl()}
              placeholder="Enter document URL..."
              className={`w-full px-4 py-3 pr-12 rounded-lg border focus:outline-none focus:ring-2 focus:ring-primary-500 ${
                darkMode 
                  ? 'bg-gray-700 border-gray-600 text-white placeholder-gray-400' 
                  : 'bg-white border-gray-300 text-gray-900 placeholder-gray-500'
              }`}
            />
            <button
              onClick={handleFetchFromUrl}
              disabled={loading || !urlInput.trim()}
              className={`absolute right-2 top-1/2 transform -translate-y-1/2 p-2 rounded-lg ${
                loading || !urlInput.trim()
                  ? 'opacity-50 cursor-not-allowed'
                  : 'hover:bg-gray-100 dark:hover:bg-gray-600'
              }`}
            >
              <ArrowRightIcon className={`h-5 w-5 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`} />
            </button>
          </div>

          {loading && (
            <div className="flex items-center justify-center py-8">
              <div className="animate-spin rounded-full h-8 w-8 border-4 border-primary-200 border-t-primary-600"></div>
              <span className={`ml-2 ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>Fetching document...</span>
            </div>
          )}

          {error && (
            <div className={`p-3 rounded-lg ${darkMode ? 'bg-red-900/20 border-red-700' : 'bg-red-50 border-red-200'} border`}>
              <p className={`text-sm ${darkMode ? 'text-red-400' : 'text-red-700'}`}>{error}</p>
            </div>
          )}
        </div>
      </div>
    )
  }

  return null
}
