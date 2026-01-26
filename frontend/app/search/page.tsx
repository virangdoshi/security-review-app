'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useDarkMode } from '@/contexts/DarkModeContext'
import Header from '@/components/Header'
import { MagnifyingGlassIcon, DocumentIcon, CheckCircleIcon, ExclamationTriangleIcon } from '@heroicons/react/24/outline'
import { Document } from '@/types'

export default function SearchPage() {
  const router = useRouter()
  const { darkMode } = useDarkMode()
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState<Document[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selectedDocument, setSelectedDocument] = useState<Document | null>(null)
  const [recentSearches, setRecentSearches] = useState<string[]>([])
  const [selectionMessage, setSelectionMessage] = useState('')

  useEffect(() => {
    const searches = localStorage.getItem('recentSearches')
    if (searches) {
      setRecentSearches(JSON.parse(searches))
    }
  }, [])

  const handleSearch = async () => {
    if (!searchQuery.trim()) return

    setLoading(true)
    setError(null)

    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/documents/search?q=${encodeURIComponent(searchQuery)}`)
      
      if (response.ok) {
        const data = await response.json()
        setSearchResults(data.documents || [])
        
        // Save to recent searches
        const searches = [searchQuery, ...recentSearches.filter(s => s !== searchQuery)].slice(0, 5)
        setRecentSearches(searches)
        localStorage.setItem('recentSearches', JSON.stringify(searches))
        
        // Verbose success message
        if (data.documents && data.documents.length > 0) {
          console.log(`Found ${data.documents.length} documents matching "${searchQuery}"`)
        }
      } else {
        throw new Error('Search failed')
      }
    } catch (error) {
      setError('Failed to search documents. Please try again.')
      setSearchResults([])
    } finally {
      setLoading(false)
    }
  }

  const handleDocumentSelect = (document: Document) => {
    setSelectedDocument(document)
    const displayName = document.filename || document.title || 'Document'
    setSelectionMessage(`Selected "${displayName}" for security review and threat modeling!`)
    // Navigate to analysis with the selected document
    setTimeout(() => {
      if (document.id) {
        router.push(`/analysis?documentId=${document.id}`)
      } else {
        // Try to get the document ID by fetching recent documents
        const fetchDocumentId = async () => {
          try {
            const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/documents/documents?limit=10`)
            if (response.ok) {
              const documents = await response.json()
              const matchingDoc = documents.find((doc: Document) => doc.filename === document.filename || doc.title === document.title)
              if (matchingDoc?.id) {
                router.push(`/analysis?documentId=${matchingDoc.id}`)
                return
              }
            }
          } catch (error) {
            console.warn('Failed to fetch document ID:', error)
          }
          // If still no ID, update message but don't fail
          setSelectionMessage(prev => prev + ' (Please navigate to Analysis page manually)')
        }
        fetchDocumentId()
      }
    }, 1500)
  }

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleSearch()
    }
  }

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
            Search Documents
          </h1>
          <p className={`mt-2 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
            Find and select existing documents for analysis
          </p>
        </div>

        <div className={`max-w-2xl mx-auto p-8 ${darkMode ? 'bg-gray-800' : 'bg-white'} rounded-lg shadow-lg`}>
          {!selectedDocument ? (
            <>
              <div className="mb-6">
                <div className="relative">
                  <MagnifyingGlassIcon className={`absolute left-3 top-1/2 transform -translate-y-1/2 h-5 w-5 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`} />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    onKeyPress={handleKeyPress}
                    placeholder="Search documents by title, content, or metadata..."
                    className={`w-full pl-10 pr-4 py-3 rounded-lg border transition-colors ${
                      darkMode 
                        ? 'bg-gray-700 border-gray-600 text-white placeholder-gray-400 focus:border-primary-500' 
                        : 'bg-white border-gray-300 text-gray-900 placeholder-gray-500 focus:border-primary-500'
                    } focus:outline-none focus:ring-2 focus:ring-primary-500/20`}
                  />
                  <button
                    onClick={handleSearch}
                    disabled={loading || !searchQuery.trim()}
                    className={`absolute right-2 top-1/2 transform -translate-y-1/2 px-3 py-1 rounded-md text-sm font-medium transition-colors ${
                      loading || !searchQuery.trim()
                        ? 'bg-gray-300 text-gray-500 cursor-not-allowed'
                        : darkMode
                          ? 'bg-primary-600 hover:bg-primary-700 text-white'
                          : 'bg-primary-500 hover:bg-primary-600 text-white'
                    }`}
                  >
                    {loading ? 'Searching...' : 'Search'}
                  </button>
                </div>
              </div>

              {searchResults.length > 0 && (
                <div className="space-y-3">
                  <h3 className={`text-lg font-semibold mb-3 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    Found {searchResults.length} document{searchResults.length !== 1 ? 's' : ''}
                  </h3>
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
                      <div className="flex items-start justify-between">
                        <div className="flex-1 min-w-0">
                          <h4 className={`font-medium mb-1 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                            {doc.metadata?.title || doc.filename}
                          </h4>
                          <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} truncate mb-2`}>
                            {doc.content?.substring(0, 150)}...
                          </p>
                          <div className={`text-xs ${darkMode ? 'text-gray-500' : 'text-gray-500'}`}>
                            {new Date(Date.now()).toLocaleDateString()}
                          </div>
                        </div>
                        <DocumentIcon className={`h-5 w-5 ml-3 flex-shrink-0 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`} />
                      </div>
                    </button>
                  ))}
                </div>
              )}

              {searchQuery && searchResults.length === 0 && !loading && (
                <div className={`text-center py-8 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                  <MagnifyingGlassIcon className="h-12 w-12 mx-auto mb-4 opacity-50" />
                  <p>No documents found matching "{searchQuery}"</p>
                  <p className="text-sm mt-2">Try different keywords or check your spelling</p>
                </div>
              )}

              {!searchQuery && recentSearches.length === 0 && (
                <div className={`text-center py-8 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                  <MagnifyingGlassIcon className="h-12 w-12 mx-auto mb-4 opacity-50" />
                  <p>Enter a search term to find documents</p>
                  <p className="text-sm mt-2">Search by title, content, or metadata</p>
                </div>
              )}

              {!searchQuery && recentSearches.length > 0 && (
                <div className={`p-4 rounded-lg ${darkMode ? 'bg-gray-700' : 'bg-gray-100'}`}>
                  <h3 className={`text-sm font-medium mb-3 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                    Recent Searches (Last 5)
                  </h3>
                  <div className="space-y-2">
                    {recentSearches.map((search, index) => (
                      <button
                        key={index}
                        onClick={() => {
                          setSearchQuery(search)
                          handleSearch()
                        }}
                        className={`block w-full text-left p-3 rounded transition-colors ${darkMode ? 'bg-gray-600 hover:bg-gray-500 text-gray-300' : 'bg-white hover:bg-gray-50 text-gray-700'}`}
                      >
                        <div className="flex items-center">
                          <MagnifyingGlassIcon className={`h-4 w-4 mr-2 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`} />
                          <span className="text-sm">{search}</span>
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              )}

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
                Document Selected!
              </h3>
              <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} mb-2`}>
                {selectionMessage}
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
