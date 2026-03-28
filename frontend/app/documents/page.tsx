'use client'

import { useState, useEffect } from 'react'
import { ArrowLeftIcon, DocumentTextIcon } from '@heroicons/react/24/outline'
import IntegrationsDocumentSelector from '@/components/IntegrationsDocumentSelector'
import DocumentWorkflow from '@/components/DocumentWorkflow'
import Header from '@/components/Header'
import SidebarNavigation from '@/components/SidebarNavigation'
import BreadcrumbNav from '@/components/BreadcrumbNav'
import PageTransition from '@/components/PageTransition'
import { useDarkMode } from '@/contexts/DarkModeContext'
import { useRouter, useSearchParams } from 'next/navigation'
import { Document } from '@/types'

type DocumentMode = 'upload' | 'search' | 'fetch' | 'idle'

export default function DocumentsPage() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const { darkMode } = useDarkMode()
  const [mounted, setMounted] = useState(false)

  const modeParam = searchParams.get('mode')
  const initialMode: DocumentMode = modeParam === 'upload' || modeParam === 'search' || modeParam === 'fetch' ? modeParam : 'idle'

  useEffect(() => {
    setMounted(true)
  }, [])

  const redirectToAnalysis = (document: Document) => {
    if (document.id) {
      const params = new URLSearchParams({ documentId: document.id })
      const auto = document.auto_analysis
      if (auto?.started && auto.analysis_id) {
        params.set('analysisId', auto.analysis_id)
      }
      router.push(`/analysis?${params.toString()}`)
    } else {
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
        console.warn('Document ID not found, please select the document again')
      }
      fetchDocumentId()
    }
  }

  const handleDocumentSelected = (document: Document) => {
    redirectToAnalysis(document)
  }

  if (!mounted) return null

  return (
    <div className={`min-h-screen ${darkMode ? 'bg-gray-900' : 'bg-gray-50'} overflow-x-hidden`}>
      <div className="flex h-screen overflow-hidden">
        <SidebarNavigation />
        <div className="flex-1 flex flex-col overflow-hidden">
          <Header />
          <div className="flex-1 overflow-y-auto">
            <div className="w-full max-w-full mx-auto px-3 sm:px-4 lg:px-6 py-2 lg:py-4">
              <div className={`${darkMode ? 'text-white' : 'text-gray-900'} min-w-0`}>
                {/* Breadcrumb Navigation */}
                <div className="mb-4">
                  <BreadcrumbNav 
                    items={[
                      { label: 'Dashboard', href: '/' },
                      { label: 'Documents', active: true }
                    ]} 
                    darkMode={darkMode} 
                  />
                </div>
                <PageTransition isEntering={true}>
                  <div className="mb-4 sm:mb-6">
                    <div className={`flex items-center gap-4 p-4 sm:p-6 rounded-xl ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'} border shadow-sm`}>
                      <button
                        onClick={() => router.push('/')}
                        className={`flex items-center gap-2 px-3 py-2 rounded-lg ${darkMode ? 'bg-gray-700 text-gray-300 hover:bg-gray-600' : 'bg-gray-100 text-gray-700 hover:bg-gray-200'} transition-colors`}
                      >
                        <ArrowLeftIcon className="h-3 w-3" />
                        Back to Dashboard
                      </button>
                      <div className="flex items-center gap-3">
                        <div className={`p-1.5 rounded-lg ${darkMode ? 'bg-green-900' : 'bg-green-100'}`}>
                          <DocumentTextIcon className={`h-4 w-4 ${darkMode ? 'text-green-400' : 'text-green-600'}`} />
                        </div>
                        <div>
                          <h1 className={`text-xl sm:text-2xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                            Documents
                          </h1>
                          <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                            Add a document (upload, search, fetch) or choose from existing
                          </p>
                        </div>
                      </div>
                    </div>
                  </div>
                </PageTransition>
                <div className={`mb-6 ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'} rounded-xl border shadow-lg overflow-hidden p-4 sm:p-6`}>
                  <h2 className={`text-lg font-semibold mb-4 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    Add a document
                  </h2>
                  <DocumentWorkflow
                    inlineMode={true}
                    initialMode={initialMode}
                    onDocumentReady={redirectToAnalysis}
                    darkMode={darkMode}
                  />
                </div>
                <div className={`${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'} rounded-xl lg:rounded-2xl border shadow-lg overflow-hidden p-4 sm:p-6 lg:p-8`}>
                  <h2 className={`text-lg font-semibold mb-4 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    Browse existing documents
                  </h2>
                  <IntegrationsDocumentSelector onDocumentSelected={handleDocumentSelected} />
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
