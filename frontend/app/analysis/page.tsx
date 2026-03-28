'use client'

import { useState, useEffect } from 'react'
import { useSearchParams } from 'next/navigation'
import { ArrowLeftIcon, ShieldCheckIcon } from '@heroicons/react/24/outline'
import AnalysisResults from '@/components/AnalysisResults'
import Header from '@/components/Header'
import SidebarNavigation from '@/components/SidebarNavigation'
import BreadcrumbNav from '@/components/BreadcrumbNav'
import PageTransition from '@/components/PageTransition'
import { useDarkMode } from '@/contexts/DarkModeContext'
import { useRouter } from 'next/navigation'
import { Analysis, Document } from '@/types'

export default function AnalysisPage() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const { darkMode } = useDarkMode()
  const [mounted, setMounted] = useState(false)
  const [currentDocument, setCurrentDocument] = useState<Document | null>(null)
  const [currentAnalysis, setCurrentAnalysis] = useState<Analysis | null>(null)

  useEffect(() => {
    setMounted(true)
    const documentId = searchParams.get('documentId')
    if (documentId && documentId !== 'undefined' && documentId !== 'null') {
      // Fetch document details
      fetchDocument(documentId)
    }
  }, [searchParams])

  const fetchDocument = async (documentId: string) => {
    if (!documentId || documentId === 'undefined' || documentId === 'null') {
      console.warn('Invalid document ID provided, skipping fetch')
      return
    }
    
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/documents/${documentId}`)
      if (response.ok) {
        const document = await response.json()
        setCurrentDocument(document)
      }
    } catch (error) {
      console.error('Error fetching document:', error)
    }
  }

  const handleAnalysisCompleted = (analysis: Analysis) => {
    setCurrentAnalysis(analysis)
    router.push('/managed-chat')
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
                <div className="mb-4">
                  <BreadcrumbNav 
                    items={[
                      { label: 'Dashboard', href: '/' },
                      { label: 'Security Analysis', active: true }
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
                        <ArrowLeftIcon className="h-4 w-4" />
                        Back to Dashboard
                      </button>
                      <div className="flex items-center gap-3">
                        <div className={`p-2 rounded-lg ${darkMode ? 'bg-red-900' : 'bg-red-100'}`}>
                          <ShieldCheckIcon className={`h-5 w-5 ${darkMode ? 'text-red-400' : 'text-red-600'}`} />
                        </div>
                        <div>
                          <h1 className={`text-xl sm:text-2xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                            Security Analysis
                          </h1>
                          <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                            View detailed security analysis and threat assessment
                          </p>
                        </div>
                      </div>
                    </div>
                  </div>
                </PageTransition>
                <div className={`${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'} rounded-xl lg:rounded-2xl border shadow-lg overflow-hidden p-4 sm:p-6 lg:p-8`}>
                  {currentDocument ? (
                    <AnalysisResults 
                      document={currentDocument} 
                      existingAnalysisId={searchParams.get('analysisId')}
                      onAnalysisCompleted={handleAnalysisCompleted}
                      darkMode={darkMode}
                    />
                  ) : (
                    <div className="text-center py-12">
                      <ShieldCheckIcon className={`h-12 w-12 mx-auto mb-4 ${darkMode ? 'text-gray-600' : 'text-gray-400'}`} />
                      <h3 className={`text-lg font-medium mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                        No Document Selected
                      </h3>
                      <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} mb-6`}>
                        Please select a document to analyze
                      </p>
                      <button
                        onClick={() => router.push('/documents')}
                        className={`px-4 py-2 rounded-lg ${darkMode ? 'bg-primary-600 hover:bg-primary-700' : 'bg-primary-500 hover:bg-primary-600'} text-white transition-colors`}
                      >
                        Upload Document
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
