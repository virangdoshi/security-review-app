'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useDarkMode } from '@/contexts/DarkModeContext'
import Header from '@/components/Header'
import { ArrowRightIcon, CheckCircleIcon, ExclamationTriangleIcon, LinkIcon } from '@heroicons/react/24/outline'
import { Document } from '@/types'

export default function FetchPage() {
  const router = useRouter()
  const { darkMode } = useDarkMode()
  const [urlInput, setUrlInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState(false)
  const [recentFetches, setRecentFetches] = useState<{url: string, date: string}[]>([])
  const [fetchMessage, setFetchMessage] = useState('')

  useEffect(() => {
    const fetches = localStorage.getItem('recentFetches')
    if (fetches) {
      setRecentFetches(JSON.parse(fetches))
    }
  }, [])

  const validateUrl = (url: string) => {
    try {
      new URL(url)
      return true
    } catch {
      return false
    }
  }

  const handleFetch = async () => {
    if (!urlInput.trim()) {
      setError('Please enter a URL')
      return
    }

    if (!validateUrl(urlInput)) {
      setError('Please enter a valid URL')
      return
    }

    setLoading(true)
    setError(null)

    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/fetch-document-by-url`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ url: urlInput })
      })

      if (response.ok) {
        const document: Document = await response.json()
        setSuccess(true)
        const displayName = document.title || document.filename || new URL(urlInput).pathname.split('/').pop() || 'Document'
        setFetchMessage(`Successfully fetched "${displayName}" for security review and threat modeling!`)
        
        // Save to recent fetches
        const fetches = [
          { url: urlInput, date: new Date().toISOString() },
          ...recentFetches.filter(f => f.url !== urlInput)
        ].slice(0, 5)
        setRecentFetches(fetches)
        localStorage.setItem('recentFetches', JSON.stringify(fetches))
        
        // Wait for document ID if not immediately available
        const waitForDocumentId = async (retries = 3, delay = 1000) => {
          for (let i = 0; i < retries; i++) {
            if (document.id) {
              router.push(`/analysis?documentId=${document.id}`)
              return
            }
            // If no ID, try fetching the document details
            try {
              const fetchResponse = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/documents/documents?limit=5`)
              if (fetchResponse.ok) {
                const documents = await fetchResponse.json()
                const latestDoc = documents.find((doc: Document) => 
                  doc.title === document.title || 
                  doc.filename === document.filename ||
                  doc.source_url === urlInput
                )
                if (latestDoc?.id) {
                  router.push(`/analysis?documentId=${latestDoc.id}`)
                  return
                }
              }
            } catch (fetchError) {
              console.warn('Failed to fetch document details:', fetchError)
            }
            
            // Wait before next retry
            await new Promise(resolve => setTimeout(resolve, delay))
          }
          
          // If still no ID after retries, show message but don't fail
          console.warn('Could not get document ID after retries, please navigate manually')
          setFetchMessage(prev => prev + ' (Please navigate to Analysis page manually)')
        }
        
        setTimeout(() => {
          waitForDocumentId()
        }, 2000)
      } else {
        throw new Error('Failed to fetch document')
      }
    } catch (error) {
      setError('Failed to fetch document. Please check the URL and try again.')
    } finally {
      setLoading(false)
    }
  }

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleFetch()
    }
  }

  const exampleUrls = [
    'https://example.com/security-policy.pdf',
    'https://raw.githubusercontent.com/user/repo/main/README.md',
    'https://company.com/docs/architecture.md'
  ]

  return (
    <div className={`min-h-screen ${darkMode ? 'bg-gray-900' : 'bg-gray-50'}`}>
      <Header />
      
      <div className="max-w-4xl mx-auto px-4 py-8">
        <div className="mb-8">
          <button
            onClick={() => router.back()}
            className={`text-sm ${darkMode ? 'text-gray-400 hover:text-gray-300' : 'text-gray-600 hover:text-gray-800'} mb-4`}
          >
            ← Back
          </button>
          <h1 className={`text-3xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            Fetch from URL
          </h1>
          <p className={`mt-2 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
            Import and analyze documents from external URLs
          </p>
        </div>

        <div className={`max-w-2xl mx-auto p-8 ${darkMode ? 'bg-gray-800' : 'bg-white'} rounded-lg shadow-lg`}>
          {!success ? (
            <>
              <div className="mb-6">
                <label className={`block text-sm font-medium mb-2 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                  Document URL
                </label>
                <div className="relative">
                  <LinkIcon className={`absolute left-3 top-1/2 transform -translate-y-1/2 h-5 w-5 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`} />
                  <input
                    type="url"
                    value={urlInput}
                    onChange={(e) => setUrlInput(e.target.value)}
                    onKeyPress={handleKeyPress}
                    placeholder="https://example.com/document.pdf"
                    className={`w-full pl-10 pr-4 py-3 rounded-lg border transition-colors ${
                      darkMode 
                        ? 'bg-gray-700 border-gray-600 text-white placeholder-gray-400 focus:border-primary-500' 
                        : 'bg-white border-gray-300 text-gray-900 placeholder-gray-500 focus:border-primary-500'
                    } focus:outline-none focus:ring-2 focus:ring-primary-500/20`}
                  />
                </div>
              </div>

              <div className="mb-6">
                <button
                  onClick={handleFetch}
                  disabled={loading || !urlInput.trim()}
                  className={`w-full py-3 px-4 rounded-lg font-medium transition-colors flex items-center justify-center ${
                    loading || !urlInput.trim()
                      ? 'bg-gray-300 text-gray-500 cursor-not-allowed'
                      : darkMode
                        ? 'bg-primary-600 hover:bg-primary-700 text-white'
                        : 'bg-primary-500 hover:bg-primary-600 text-white'
                  }`}
                >
                  {loading ? (
                    <>
                      <div className="animate-spin rounded-full h-4 w-4 border-2 border-white border-t-transparent mr-2"></div>
                      Fetching Document...
                    </>
                  ) : (
                    <>
                      <ArrowRightIcon className="h-4 w-4 mr-2" />
                      Fetch Document
                    </>
                  )}
                </button>
              </div>

              <div className={`p-4 rounded-lg ${darkMode ? 'bg-gray-700' : 'bg-gray-100'}`}>
                <h3 className={`text-sm font-medium mb-3 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                  Supported Formats
                </h3>
                <div className="grid grid-cols-2 gap-2 text-sm">
                  <div className={`flex items-center ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                    <div className="w-2 h-2 bg-blue-500 rounded-full mr-2"></div>
                    PDF files
                  </div>
                  <div className={`flex items-center ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                    <div className="w-2 h-2 bg-green-500 rounded-full mr-2"></div>
                    Markdown files
                  </div>
                  <div className={`flex items-center ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                    <div className="w-2 h-2 bg-purple-500 rounded-full mr-2"></div>
                    Text files
                  </div>
                  <div className={`flex items-center ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                    <div className="w-2 h-2 bg-orange-500 rounded-full mr-2"></div>
                    HTML pages
                  </div>
                </div>
              </div>

              {recentFetches.length > 0 && (
                <div className={`mt-6 p-4 rounded-lg ${darkMode ? 'bg-gray-700' : 'bg-gray-100'}`}>
                  <h3 className={`text-sm font-medium mb-3 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                    Recent Fetches (Last 5)
                  </h3>
                  <div className="space-y-2">
                    {recentFetches.map((fetch, index) => (
                      <button
                        key={index}
                        onClick={() => setUrlInput(fetch.url)}
                        className={`block w-full text-left p-3 rounded transition-colors ${darkMode ? 'bg-gray-600 hover:bg-gray-500' : 'bg-white hover:bg-gray-50'}`}
                      >
                        <div className="flex items-start">
                          <LinkIcon className={`h-4 w-4 mr-2 mt-0.5 flex-shrink-0 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`} />
                          <div className="flex-1 min-w-0">
                            <p className={`text-sm truncate ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                              {fetch.url}
                            </p>
                            <p className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                              {new Date(fetch.date).toLocaleDateString()}
                            </p>
                          </div>
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div className={`mt-6 p-4 rounded-lg ${darkMode ? 'bg-gray-700' : 'bg-gray-100'}`}>
                <h3 className={`text-sm font-medium mb-3 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                  Example URLs
                </h3>
                <div className="space-y-2">
                  {exampleUrls.map((url, index) => (
                    <button
                      key={index}
                      onClick={() => setUrlInput(url)}
                      className={`block w-full text-left p-2 rounded text-sm transition-colors ${
                        darkMode 
                          ? 'bg-gray-600 hover:bg-gray-500 text-gray-300' 
                          : 'bg-gray-200 hover:bg-gray-300 text-gray-700'
                      }`}
                    >
                      {url}
                    </button>
                  ))}
                </div>
              </div>

              {error && (
                <div className={`mt-4 p-3 rounded-lg ${darkMode ? 'bg-red-900/20 border-red-700' : 'bg-red-50 border-red-200'} border`}>
                  <div className="flex items-center">
                    <ExclamationTriangleIcon className={`h-5 w-5 mr-2 ${darkMode ? 'text-red-400' : 'text-red-600'}`} />
                    <p className={`text-sm ${darkMode ? 'text-red-400' : 'text-red-700'}`}>{error}</p>
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="text-center py-8">
              <CheckCircleIcon className={`h-16 w-16 mx-auto mb-4 text-green-500`} />
              <h3 className={`text-lg font-semibold mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                Document Fetched Successfully!
              </h3>
              <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} mb-2`}>
                {fetchMessage}
              </p>
              <p className={`text-xs ${darkMode ? 'text-gray-500' : 'text-gray-500'}`}>
                Redirecting to security analysis...
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
