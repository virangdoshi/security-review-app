'use client'

import { useState, useEffect } from 'react'
import { useSearchParams } from 'next/navigation'
import { ArrowLeftIcon, ShieldCheckIcon, Bars3Icon, XMarkIcon } from '@heroicons/react/24/outline'
import AnalysisResults from '@/components/AnalysisResults'
import Header from '@/components/Header'
import Sidebar from '@/components/Sidebar'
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
  const [sidebarOpen, setSidebarOpen] = useState(false)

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
    router.push(`/chat?analysisId=${analysis.analysis_id}`)
  }

  if (!mounted) return null

  return (
    <div className={`min-h-screen ${darkMode ? 'bg-gray-900' : 'bg-gray-50'} overflow-x-hidden`}>
      <Header />
      
      {/* Mobile menu button */}
      <div className="lg:hidden fixed top-16 left-4 z-50">
        <button
          onClick={() => setSidebarOpen(!sidebarOpen)}
          className={`p-2.5 rounded-lg ${darkMode ? 'bg-gray-800 text-white' : 'bg-white text-gray-900'} shadow-lg border ${darkMode ? 'border-gray-700' : 'border-gray-200'} transition-all duration-200 hover:scale-105`}
        >
          {sidebarOpen ? <XMarkIcon className="h-5 w-5" /> : <Bars3Icon className="h-5 w-5" />}
        </button>
      </div>

      {/* Responsive Container */}
      <div className="w-full max-w-full mx-auto px-3 sm:px-4 lg:px-6 py-2 lg:py-4">
        {/* Responsive Layout Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 lg:gap-6 relative">
          {/* Sidebar - Responsive */}
          <div className="lg:col-span-3 xl:col-span-2 lg:sticky lg:top-20 h-fit lg:max-h-[calc(100vh-5rem)] overflow-y-auto">
            <Sidebar
              activeTab="analysis"
              currentDocument={currentDocument}
              currentAnalysis={currentAnalysis}
              darkMode={darkMode}
              sidebarOpen={sidebarOpen}
              setSidebarOpen={setSidebarOpen}
              useRouting={true}
            />
          </div>
            
          {/* Main Content Area - Responsive */}
          <div className={`lg:col-span-9 xl:col-span-10 ${darkMode ? 'text-white' : 'text-gray-900'} min-w-0`}>
            {/* Breadcrumb Navigation */}
            <div className="mb-4">
              <BreadcrumbNav 
                items={[
                  { label: 'Dashboard', href: '/' },
                  { label: 'Security Analysis', active: true }
                ]} 
                darkMode={darkMode} 
              />
            </div>

            {/* Page Header */}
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

            {/* Main Content */}
            <div className={`${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'} rounded-xl lg:rounded-2xl border shadow-lg overflow-hidden p-4 sm:p-6 lg:p-8`}>
              {currentDocument ? (
                <AnalysisResults 
                  document={currentDocument} 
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
                    onClick={() => router.push('/upload')}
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
  )
}
