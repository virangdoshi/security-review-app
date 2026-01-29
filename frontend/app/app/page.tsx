'use client'

import { useState, useEffect } from 'react'
import { ShieldCheckIcon, Bars3Icon, XMarkIcon, ArrowLeftIcon } from '@heroicons/react/24/outline'
import DocumentWorkflow from '@/components/DocumentWorkflow'
import AnalysisResults from '@/components/AnalysisResults'
import ChatInterface from '@/components/ChatInterface'
import KnowledgeIntegrations from '@/components/KnowledgeIntegrations'
import IntegrationsDocumentSelector from '@/components/IntegrationsDocumentSelector'
import MetricsDashboard from '@/components/MetricsDashboard'
import PreviousReviews from '@/components/PreviousReviews'
import SettingsPage from '@/components/SettingsPage'
import CommandPalette from '@/components/CommandPalette'
import Header from '@/components/Header'
import Sidebar from '@/components/Sidebar'
import BreadcrumbNav from '@/components/BreadcrumbNav'
import PageTransition from '@/components/PageTransition'
import { Analysis, Document } from '@/types'
import { useDarkMode } from '@/contexts/DarkModeContext'
import { useRouter } from 'next/navigation'

export default function App() {
  const router = useRouter()
  const { darkMode } = useDarkMode()
  const [currentDocument, setCurrentDocument] = useState<Document | null>(null)
  const [currentAnalysis, setCurrentAnalysis] = useState<Analysis | null>(null)
  const [pendingAnalysis, setPendingAnalysis] = useState<{ analysis_id: string; status: string; message: string } | null>(null)
  const [activeTab, setActiveTab] = useState<'upload-document' | 'analysis' | 'chat' | 'knowledge' | 'metrics' | 'settings' | 'previous-reviews'>('upload-document')
  const [documentSource, setDocumentSource] = useState<'upload' | 'integrations'>('upload')
  const [recentAnalyses, setRecentAnalyses] = useState<Analysis[]>([])
  const [loadingRecentAnalyses, setLoadingRecentAnalyses] = useState(true)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [mounted, setMounted] = useState(false)
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false)

  // Prevent hydration mismatch
  useEffect(() => {
    setMounted(true)
  }, [])

  // Keyboard shortcuts
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Command/Ctrl + K for command palette
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault()
        setCommandPaletteOpen(true)
      }
      // Escape to close command palette
      if (e.key === 'Escape' && commandPaletteOpen) {
        setCommandPaletteOpen(false)
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [commandPaletteOpen])

  const apiBaseUrl = process.env.NEXT_PUBLIC_API_URL

  const handleDocumentUploaded = (document: Document) => {
    setCurrentDocument(document)
    if (pendingAnalysis) {
      // If we have a pending analysis, go directly to chat
      setActiveTab('chat')
    } else {
      setActiveTab('analysis')
    }
  }

  const handleAnalysisStarted = (analysis: { analysis_id: string; status: string; message: string }) => {
    setPendingAnalysis(analysis)
  }

  const handleDocumentSelected = (document: Document) => {
    setCurrentDocument(document)
    setActiveTab('analysis')
  }

  const handleAnalysisCompleted = (analysis: Analysis) => {
    setCurrentAnalysis(analysis)
    setActiveTab('chat')
  }

  // Fetch recent analyses on component mount
  useEffect(() => {
    const fetchRecentAnalyses = async () => {
      try {
        if (!apiBaseUrl) {
          throw new Error('NEXT_PUBLIC_API_URL is not set')
        }

        // Fetch all analyses to get accurate counts
        const response = await fetch(`${apiBaseUrl}/api/analysis/analyses`)
        if (response.ok) {
          const data = await response.json()
          const parsedAnalyses = Array.isArray(data) ? data : (data.analyses || [])
          setRecentAnalyses(parsedAnalyses)
          console.log('Fetched analyses:', parsedAnalyses.length, 'analyses')
        }
      } catch (error) {
        console.error('Failed to fetch recent analyses:', error)
      } finally {
        setLoadingRecentAnalyses(false)
      }
    }

    fetchRecentAnalyses()
  }, [apiBaseUrl])

  // Poll for analysis completion when we have a pending analysis
  useEffect(() => {
    if (!pendingAnalysis || !apiBaseUrl) return

    const pollAnalysis = async () => {
      try {
        const response = await fetch(`${apiBaseUrl}/api/analysis/analysis/${pendingAnalysis.analysis_id}`)
        if (response.ok) {
          const analysis = await response.json()
          if (analysis.status === 'completed') {
            setCurrentAnalysis(analysis)
            setPendingAnalysis(null)
          }
        }
      } catch (error) {
        console.error('Failed to poll analysis:', error)
      }
    }

    const interval = setInterval(pollAnalysis, 2000) // Poll every 2 seconds
    return () => clearInterval(interval)
  }, [pendingAnalysis, apiBaseUrl])

  const handleAnalysisSelected = (analysis: Analysis) => {
    setCurrentAnalysis(analysis)
    setActiveTab('chat')
  }

  return (
    <div className={`min-h-screen ${darkMode ? 'bg-gray-900' : 'bg-gray-50'} overflow-x-hidden`}>
      <Header />
      
      {/* Mobile Navigation Buttons */}
      <div className="lg:hidden fixed top-16 left-4 z-50 flex gap-2">
        <button
          onClick={() => router.push('/')}
          className={`p-2.5 rounded-lg ${darkMode ? 'bg-gray-800 text-white' : 'bg-white text-gray-900'} shadow-lg border ${darkMode ? 'border-gray-700' : 'border-gray-200'} transition-all duration-200 hover:scale-105`}
        >
          <ArrowLeftIcon className="h-5 w-5" />
        </button>
        <button
          onClick={() => setSidebarOpen(!sidebarOpen)}
          className={`p-2.5 rounded-lg ${darkMode ? 'bg-gray-800 text-white' : 'bg-white text-gray-900'} shadow-lg border ${darkMode ? 'border-gray-700' : 'border-gray-200'} transition-all duration-200 hover:scale-105`}
        >
          {sidebarOpen ? <XMarkIcon className="h-5 w-5" /> : <Bars3Icon className="h-5 w-5" />}
        </button>
      </div>

      {/* Responsive Container */}
      <div className="w-full max-w-screen-2xl mx-auto px-3 sm:px-4 lg:px-6 py-2 lg:py-4">
        {/* Breadcrumb Navigation */}
        <div className="mb-4">
          <BreadcrumbNav 
            items={[{ label: 'Security Analysis Workspace', active: true }]} 
            darkMode={darkMode} 
          />
        </div>

        {/* App Header */}
        <PageTransition isEntering={true}>
          <div className="mb-4 sm:mb-6">
            <div className={`flex items-center justify-between p-4 sm:p-6 rounded-xl ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'} border shadow-sm`}>
              <div className="flex items-center gap-4">
                <button
                  onClick={() => router.push('/')}
                  className={`hidden lg:flex items-center gap-2 px-3 py-2 rounded-lg ${darkMode ? 'bg-gray-700 text-gray-300 hover:bg-gray-600' : 'bg-gray-100 text-gray-700 hover:bg-gray-200'} transition-colors`}
                >
                  <ArrowLeftIcon className="h-4 w-4" />
                  Back to Dashboard
                </button>
                <div>
                  <h1 className={`text-xl sm:text-2xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    Security Analysis Workspace
                  </h1>
                  <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                    🛡️ Automated security analysis with AI-powered threat detection
                  </p>
                </div>
              </div>
            </div>
          </div>
        </PageTransition>

        {/* Responsive Layout Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-4 lg:gap-6 relative">
          {/* Sidebar - Responsive */}
          <div className="lg:col-span-1 lg:sticky lg:top-20 h-fit lg:max-h-[calc(100vh-5rem)] overflow-y-auto">
            <Sidebar
              activeTab={activeTab}
              onTabChange={setActiveTab}
              currentDocument={currentDocument}
              currentAnalysis={currentAnalysis}
              darkMode={darkMode}
              sidebarOpen={sidebarOpen}
              setSidebarOpen={setSidebarOpen}
            />
          </div>
            
          {/* Main Content Area - Responsive */}
          <div className={`lg:col-span-3 ${darkMode ? 'text-white' : 'text-gray-900'} min-w-0`}>
            {/* Tab Content with Better Visual Hierarchy */}
            <div className="animate-in">
              {/* Content Header - Only show if not upload-document tab */}
              {activeTab !== 'upload-document' && (
                <div className={`mb-2 p-3 rounded-lg ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'} border shadow-sm`}>
                  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                    <div className="flex-1 min-w-0">
                      <h2 className="text-lg sm:text-xl font-bold mb-1 transition-all duration-300 hover:scale-105 break-words">
                        {activeTab === 'analysis' && 'Start a security review'}
                        {activeTab === 'chat' && '💬 AI Security Chat'}
                        {activeTab === 'knowledge' && '📚 Knowledge Integrations'}
                        {activeTab === 'metrics' && '📊 Metrics & Trends'}
                        {activeTab === 'settings' && '⚙️ Settings'}
                        {activeTab === 'previous-reviews' && '📋 Previous Reviews'}
                      </h2>
                      <p className={`text-xs sm:text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} transition-all duration-300 break-words`}>
                        {activeTab === 'analysis' && 'Provide a document for review'}
                        {activeTab === 'chat' && 'Discuss findings with AI security expert'}
                        {activeTab === 'knowledge' && 'Manage knowledge bases and integrations'}
                        {activeTab === 'metrics' && 'View security metrics and trends'}
                        {activeTab === 'settings' && 'Configure application settings and preferences'}
                        {activeTab === 'previous-reviews' && 'Review past security analyses and reports'}
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-2 flex-shrink-0">
                      {currentDocument && !currentAnalysis && (
                        <div className={`px-3 py-1.5 rounded-lg text-xs font-medium transform transition-all duration-300 hover:scale-105 whitespace-nowrap ${
                          darkMode ? 'bg-green-900 text-green-300 hover:bg-green-800' : 'bg-green-100 text-green-800 hover:bg-green-200'
                        }`}>
                          Document Ready
                        </div>
                      )}
                      {currentAnalysis && (
                        <div className={`px-3 py-1.5 rounded-lg text-xs font-medium transform transition-all duration-300 hover:scale-105 whitespace-nowrap ${
                          darkMode ? 'bg-blue-900 text-blue-300 hover:bg-blue-800' : 'bg-blue-100 text-blue-800 hover:bg-blue-200'
                        }`}>
                          Analysis Complete
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              )}

              {/* Tab Content */}
              <div className={`${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'} rounded-xl lg:rounded-2xl border shadow-lg overflow-hidden p-3 sm:p-4 lg:p-6 transform transition-all duration-300 hover:shadow-xl`}>
                <div className="transition-all duration-500 ease-out w-full overflow-x-hidden">
                  {activeTab === 'upload-document' && (
                    <div className="animate-slide-in-left w-full">
                      <DocumentWorkflow 
                        onDocumentReady={handleDocumentUploaded} 
                        onAnalysisStarted={handleAnalysisStarted}
                        darkMode={darkMode} 
                      />
                    </div>
                  )}
                  {activeTab === 'analysis' && currentDocument && (
                    <div className="animate-slide-in-left w-full">
                      <AnalysisResults 
                        document={currentDocument} 
                        onAnalysisCompleted={handleAnalysisCompleted}
                        darkMode={darkMode}
                      />
                    </div>
                  )}
                  {activeTab === 'chat' && (currentAnalysis || pendingAnalysis) && (
                    <div className="animate-slide-in-right w-full">
                      <ChatInterface analysis={currentAnalysis || undefined} pendingAnalysis={pendingAnalysis} darkMode={darkMode} />
                    </div>
                  )}
                  {activeTab === 'knowledge' && (
                    <div className="animate-slide-in-left w-full">
                      <KnowledgeIntegrations />
                    </div>
                  )}
                  {activeTab === 'metrics' && (
                    <div className="animate-slide-in-right w-full">
                      <MetricsDashboard />
                    </div>
                  )}
                  {activeTab === 'settings' && (
                    <div className="animate-slide-in-left w-full">
                      <SettingsPage />
                    </div>
                  )}
                  {activeTab === 'previous-reviews' && (
                    <div className="animate-slide-in-right w-full">
                      <PreviousReviews
                        darkMode={darkMode}
                        onAnalysisSelected={(analysis) => {
                          setCurrentAnalysis(analysis)
                          setActiveTab('chat')
                        }}
                      />
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Floating Action Button - Responsive */}
      <button
        onClick={() => setCommandPaletteOpen(true)}
        className={`fixed bottom-4 sm:bottom-6 lg:bottom-8 right-4 sm:right-6 lg:right-8 p-3 sm:p-4 rounded-full shadow-2xl transform transition-all duration-300 z-40 hover:scale-110 hover:shadow-3xl active:scale-95 group ${
          darkMode 
            ? 'bg-gradient-to-r from-primary-600 to-blue-600 text-white hover:shadow-blue-500/50 hover:from-primary-500 hover:to-blue-500' 
            : 'bg-gradient-to-r from-primary-500 to-blue-500 text-white hover:shadow-primary-500/50 hover:from-primary-600 hover:to-blue-600'
        }`}
        title="Press ⌘K for quick actions"
      >
        <svg className="w-5 h-5 sm:w-6 sm:h-6 transition-transform duration-300 group-hover:rotate-12" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
        </svg>
        <div className="absolute inset-0 rounded-full bg-white opacity-0 group-hover:opacity-20 transition-opacity duration-300 animate-ping"></div>
      </button>

      {/* Command Palette */}
      <CommandPalette
        isOpen={commandPaletteOpen}
        onClose={() => setCommandPaletteOpen(false)}
        darkMode={darkMode}
        setActiveTab={setActiveTab}
      />
    </div>
  )
}
