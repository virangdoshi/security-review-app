'use client'

import { useState, useEffect, useRef } from 'react'
import { useRouter } from 'next/navigation'
import { useDarkMode } from '@/contexts/DarkModeContext'
import Header from '@/components/Header'
import { CloudArrowUpIcon, DocumentIcon, CheckCircleIcon, ExclamationTriangleIcon } from '@heroicons/react/24/outline'
import { Document } from '@/types'

export default function UploadPage() {
  const router = useRouter()
  const { darkMode } = useDarkMode()
  const [uploading, setUploading] = useState(false)
  const [uploadedFile, setUploadedFile] = useState<File | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState(false)
  const [uploadMessage, setUploadMessage] = useState('')
  const [recentUploads, setRecentUploads] = useState<Document[]>([])
  const fileInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const fetchRecentUploads = async () => {
      try {
        const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/documents/documents?limit=5`)
        if (response.ok) {
          const documents = await response.json()
          setRecentUploads(documents)
        }
      } catch (error) {
        console.error('Failed to fetch recent uploads:', error)
      }
    }
    fetchRecentUploads()
  }, [])

  const handleFileSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (file) {
      setUploadedFile(file)
      setError(null)
      setSuccess(false)
    }
  }

  const handleDrop = (event: React.DragEvent) => {
    event.preventDefault()
    const file = event.dataTransfer.files[0]
    if (file) {
      setUploadedFile(file)
      setError(null)
      setSuccess(false)
    }
  }

  const handleDragOver = (event: React.DragEvent) => {
    event.preventDefault()
  }

  const handleUpload = async () => {
    if (!uploadedFile) return

    setUploading(true)
    setError(null)

    try {
      const formData = new FormData()
      formData.append('file', uploadedFile)

      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/documents/upload`, {
        method: 'POST',
        body: formData
      })

      if (response.ok) {
        const document: Document = await response.json()
        setSuccess(true)
        const displayName = document.filename || document.title || 'Document'
        setUploadMessage(`Successfully uploaded "${displayName}" for security review and threat modeling!`)
        
        // Wait for document ID if not immediately available
        const waitForDocumentId = async (retries = 5, delay = 1000) => {
          for (let i = 0; i < retries; i++) {
            if (document.id) {
              router.push(`/analysis?documentId=${document.id}`)
              return
            }
            // If no ID, try fetching the document details
            try {
              const fetchResponse = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/documents/documents?limit=1`)
              if (fetchResponse.ok) {
                const documents = await fetchResponse.json()
                const latestDoc = documents.find((doc: Document) => doc.filename === document.filename || doc.title === document.title)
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
          setUploadMessage(prev => prev + ' (Please navigate to Analysis page manually)')
        }
        
        setTimeout(() => {
          waitForDocumentId()
        }, 2000)
      } else {
        throw new Error('Upload failed')
      }
    } catch (error) {
      setError('Failed to upload document. Please try again.')
    } finally {
      setUploading(false)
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
            Upload Document
          </h1>
          <p className={`mt-2 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
            Upload security documents for AI-powered analysis
          </p>
        </div>

        <div className={`max-w-2xl mx-auto p-8 ${darkMode ? 'bg-gray-800' : 'bg-white'} rounded-lg shadow-lg`}>
          {!success ? (
            <>
              <div
                onDrop={handleDrop}
                onDragOver={handleDragOver}
                className={`border-2 border-dashed rounded-lg p-8 text-center transition-colors ${
                  darkMode 
                    ? 'border-gray-600 hover:border-primary-500 bg-gray-700' 
                    : 'border-gray-300 hover:border-primary-500 bg-gray-50'
                }`}
              >
                <CloudArrowUpIcon className={`h-16 w-16 mx-auto mb-4 ${darkMode ? 'text-primary-400' : 'text-primary-600'}`} />
                <h3 className={`text-lg font-semibold mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  Drop your document here
                </h3>
                <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} mb-4`}>
                  or click to browse
                </p>
                <input
                  ref={fileInputRef}
                  type="file"
                  onChange={handleFileSelect}
                  accept=".pdf,.md,.txt,.doc,.docx"
                  className="hidden"
                />
                <button
                  onClick={() => fileInputRef.current?.click()}
                  className={`px-4 py-2 rounded-md font-medium transition-colors ${
                    darkMode 
                      ? 'bg-primary-600 hover:bg-primary-700 text-white' 
                      : 'bg-primary-500 hover:bg-primary-600 text-white'
                  }`}
                >
                  Choose File
                </button>
              </div>

              {uploadedFile && (
                <div className={`mt-6 p-4 rounded-lg ${darkMode ? 'bg-gray-700' : 'bg-gray-100'}`}>
                  <div className="flex items-center justify-between">
                    <div className="flex items-center">
                      <DocumentIcon className={`h-8 w-8 mr-3 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`} />
                      <div>
                        <p className={`font-medium ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                          {uploadedFile.name}
                        </p>
                        <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                          {(uploadedFile.size / 1024 / 1024).toFixed(2)} MB
                        </p>
                      </div>
                    </div>
                    <button
                      onClick={handleUpload}
                      disabled={uploading}
                      className={`px-4 py-2 rounded-md font-medium transition-colors ${
                        uploading
                          ? 'bg-gray-400 text-gray-200 cursor-not-allowed'
                          : darkMode
                            ? 'bg-primary-600 hover:bg-primary-700 text-white'
                            : 'bg-primary-500 hover:bg-primary-600 text-white'
                      }`}
                    >
                      {uploading ? 'Uploading...' : 'Upload'}
                    </button>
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

              {recentUploads.length > 0 && (
                <div className={`mt-6 p-4 rounded-lg ${darkMode ? 'bg-gray-700' : 'bg-gray-100'}`}>
                  <h3 className={`text-sm font-medium mb-3 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                    Recent Uploads (Last 5)
                  </h3>
                  <div className="space-y-2">
                    {recentUploads.map((doc) => (
                      <div
                        key={doc.id}
                        className={`p-3 rounded flex items-center justify-between ${darkMode ? 'bg-gray-600' : 'bg-white'}`}
                      >
                        <div className="flex items-center flex-1 min-w-0">
                          <DocumentIcon className={`h-5 w-5 mr-3 flex-shrink-0 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`} />
                          <div className="flex-1 min-w-0">
                            <p className={`text-sm font-medium truncate ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                              {doc.filename}
                            </p>
                            <p className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                              {new Date(doc.uploaded_at || Date.now()).toLocaleDateString()}
                            </p>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="text-center py-8">
              <CheckCircleIcon className={`h-16 w-16 mx-auto mb-4 text-green-500`} />
              <h3 className={`text-lg font-semibold mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                Document Uploaded Successfully!
              </h3>
              <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} mb-2`}>
                {uploadMessage}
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
