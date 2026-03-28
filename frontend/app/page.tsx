'use client'

import { useState, useEffect } from 'react'
import { ShieldCheckIcon, DocumentTextIcon, ChatBubbleLeftRightIcon, ChartBarIcon, ArrowUpTrayIcon, MagnifyingGlassIcon, LinkIcon, ArrowPathIcon } from '@heroicons/react/24/outline'
import { useRouter } from 'next/navigation'
import { useDarkMode } from '@/contexts/DarkModeContext'
import Header from '@/components/Header'
import SidebarNavigation from '@/components/SidebarNavigation'
import BreadcrumbNav from '@/components/BreadcrumbNav'
import PageTransition from '@/components/PageTransition'
import RecentActivity from '@/components/RecentActivity'
import ErrorBoundary from '@/components/ErrorBoundary'

export default function Home() {
  const router = useRouter()
  const { darkMode } = useDarkMode()
  const [mounted, setMounted] = useState(false)
  const [recentAnalyses, setRecentAnalyses] = useState<any[]>([])
  const [dashboardStats, setDashboardStats] = useState({
    ingestedDocuments: 0,
    analyzedDocuments: 0,
    identifiedThreats: 0
  })
  const [loading, setLoading] = useState(true)
  const [refreshingStats, setRefreshingStats] = useState(false)

  useEffect(() => {
    setMounted(true)
    fetchRecentAnalyses()
  }, [])

  const fetchRecentAnalyses = async (opts?: { silent?: boolean }) => {
    const silent = opts?.silent === true
    try {
      if (silent) {
        setRefreshingStats(true)
      } else {
        setLoading(true)
      }
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/analysis/analyses`)
      if (response.ok) {
        const data = await response.json()
        const parsedAnalyses = Array.isArray(data) ? data : (data.analyses || [])
        setRecentAnalyses(parsedAnalyses)
        console.log('Fetched analyses:', parsedAnalyses.length, 'analyses')
      } else {
        console.error('API response not OK:', response.status)
        setRecentAnalyses([])
      }
    } catch (error) {
      console.error('Error fetching recent analyses:', error)
      setRecentAnalyses([])
    } finally {
      if (silent) {
        setRefreshingStats(false)
      } else {
        setLoading(false)
      }
    }
  }

  // Fetch dashboard stats
  useEffect(() => {
    const calculateDashboardStats = () => {
      // Calculate real stats from application state
      const uniqueDocuments = new Set(recentAnalyses.map(analysis => analysis.document_id).filter(Boolean))
      const completedAnalyses = recentAnalyses.filter(analysis => 
        analysis.status === 'completed' || analysis.status === null || analysis.status === undefined
      )
      const totalFindings = recentAnalyses.reduce((total, analysis) => {
        // Count findings as threats (findings represent identified security issues)
        if (analysis.findings && Array.isArray(analysis.findings)) {
          return total + analysis.findings.length
        }
        return total
      }, 0)
      
      const stats = {
        ingestedDocuments: uniqueDocuments.size, // Count of unique documents
        analyzedDocuments: completedAnalyses.length, // Count of completed analyses (including null status)
        identifiedThreats: totalFindings // Count of findings (actual threats identified)
      }
      setDashboardStats(stats)
      console.log('Dashboard stats calculated:', stats)
    }

    if (mounted) {
      calculateDashboardStats()
    }
  }, [mounted, recentAnalyses])

  // Calculate average security score
  const calculateAverageScore = () => {
    if (recentAnalyses.length === 0) return 0
    
    const totalScore = recentAnalyses.reduce((sum, analysis) => {
      let score = 85
      if ((analysis as any).overall_score) {
        score = (analysis as any).overall_score
      } else if (analysis.threats && analysis.threats.length > 0) {
        const threatCount = analysis.threats.length
        score = Math.max(20, 100 - (threatCount * 4))
      }
      return sum + score
    }, 0)
    
    return Math.round(totalScore / recentAnalyses.length)
  }

  const getScoreColor = (score: number) => {
    if (score >= 80) return 'bg-green-100'
    if (score >= 60) return 'bg-yellow-100'
    return 'bg-red-100'
  }

  const getScoreTextColor = (score: number) => {
    if (score >= 80) return 'text-green-600'
    if (score >= 60) return 'text-yellow-600'
    return 'text-red-600'
  }

  const averageScore = calculateAverageScore()

  // Generate recent activity from analyses
  const recentActivity = recentAnalyses.slice(0, 5).map((analysis: any, index: number) => ({
    id: analysis.id || `analysis-${index}`,
    type: 'analysis' as const,
    title: analysis.filename || analysis.document_title || analysis.document_id || `Analysis ${analysis.id?.slice(0, 8) || `#${index + 1}`}`,
    timestamp: new Date(analysis.timestamp || Date.now()).toLocaleString(),
    status: analysis.status || 'completed'
  }))

  return (
    <div className={`min-h-screen ${darkMode ? 'bg-gray-900' : 'bg-gray-50'} overflow-x-hidden`}>
      <div className="flex h-screen overflow-hidden">
        {/* Sidebar */}
        <SidebarNavigation />
        
        {/* Main Content */}
        <div className="flex-1 flex flex-col overflow-hidden">
          <Header />
          
          {/* Responsive Container */}
          <div className="flex-1 overflow-y-auto">
            <div className="w-full max-w-full mx-auto px-3 sm:px-4 lg:px-6 py-2 lg:py-4">
              {/* Hero Section - Responsive */}
              <PageTransition isEntering={true}>
                <div className="mb-3 sm:mb-4 lg:mb-6">
                  <div className={`w-full ${darkMode ? 'bg-gray-800/40 backdrop-blur-xl' : 'bg-white/60 backdrop-blur-xl'} rounded-lg shadow-md p-4 sm:p-6 lg:p-8 border ${darkMode ? 'border-gray-700/50' : 'border-white/50'} relative overflow-hidden`}>
                    <div className="flex justify-center mb-3 sm:mb-4">
                      <div className={`p-2 sm:p-2.5 rounded-lg ${darkMode ? 'bg-gradient-to-br from-primary-600 to-primary-700' : 'bg-gradient-to-br from-primary-500 to-primary-600'} shadow-md transform transition-all duration-300 hover:scale-110 hover:shadow-lg animate-float`}>
                        <ShieldCheckIcon className={`h-6 w-6 sm:h-7 sm:w-7 lg:h-8 lg:w-8 text-white transition-transform duration-300 hover:rotate-12`} />
                      </div>
                    </div>
                    
                    <h1 className={`text-xl sm:text-2xl lg:text-3xl font-bold mb-2 sm:mb-3 ${darkMode ? 'text-white' : 'text-gray-900'} leading-tight transition-all duration-300 hover:scale-105 text-center`}>
                      Security Review Assistant
                    </h1>
                    
                    <p className={`text-sm sm:text-base lg:text-lg max-w-3xl mx-auto ${darkMode ? 'text-gray-300' : 'text-gray-600'} leading-relaxed mb-4 sm:mb-6 px-2 sm:px-4 text-center`}>
                      Provide a document for review
                    </p>
                    
                    <div className="flex justify-center">
                      <button
                        onClick={() => router.push('/documents')}
                        className={`px-4 sm:px-6 py-2.5 sm:py-3 bg-gradient-to-r from-primary-500 to-primary-600 text-white rounded-md font-medium shadow-md hover:shadow-lg transform hover:-translate-y-0.5 transition-all duration-300 text-sm sm:text-base hover:scale-105 hover:from-primary-600 hover:to-primary-700 active:scale-95`}
                      >
                        <span className="flex items-center gap-2">
                          Start a security review
                          <svg className="w-4 h-4 transition-transform duration-300 group-hover:translate-x-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 7l5 5m0 0l-5 5m5-5H6" />
                          </svg>
                        </span>
                      </button>
                    </div>
                  </div>
                </div>
              </PageTransition>

              
              
              {/* Quick Stats Dashboard */}
              <div className="mb-4 sm:mb-6 lg:mb-8">
                <div className="flex justify-end mb-2">
                  <button
                    type="button"
                    onClick={() => fetchRecentAnalyses({ silent: true })}
                    disabled={refreshingStats || loading}
                    title="Refresh dashboard stats"
                    className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 text-xs font-medium transition-colors disabled:opacity-50 ${
                      darkMode
                        ? 'border-gray-600 bg-gray-800/80 text-gray-200 hover:bg-gray-700'
                        : 'border-gray-200 bg-white/80 text-gray-700 hover:bg-gray-50'
                    }`}
                  >
                    <ArrowPathIcon className={`h-3.5 w-3.5 ${refreshingStats ? 'animate-spin' : ''}`} aria-hidden />
                    Refresh stats
                  </button>
                </div>
                <div className={`grid grid-cols-1 sm:grid-cols-3 gap-3 sm:gap-4`}>
                  <div className={`p-4 sm:p-6 rounded-xl ${darkMode ? 'bg-gray-800/50 border-gray-700/50' : 'bg-white/50 border-gray-200/50'} border backdrop-blur-sm transform transition-all duration-300 hover:scale-105 hover:shadow-lg`}>
                    <div className="flex items-center justify-between mb-2">
                      <div className={`p-2 rounded-lg ${darkMode ? 'bg-blue-900/50' : 'bg-blue-100'}`}>
                        <svg className={`w-5 h-5 ${darkMode ? 'text-blue-400' : 'text-blue-600'}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                        </svg>
                      </div>
                      <span className={`text-xs font-medium ${darkMode ? 'text-green-400' : 'text-green-600'}`}>Total</span>
                    </div>
                    <div className={`text-2xl sm:text-3xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'} mb-1`}>
                      {loading ? (
                        <div className="animate-pulse">
                          <div className={`h-8 w-16 ${darkMode ? 'bg-gray-700' : 'bg-gray-200'} rounded`}></div>
                        </div>
                      ) : (
                        dashboardStats.ingestedDocuments
                      )}
                    </div>
                    <div className={`text-xs sm:text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                      Documents Ingested
                    </div>
                  </div>
                  
                  <div className={`p-4 sm:p-6 rounded-xl ${darkMode ? 'bg-gray-800/50 border-gray-700/50' : 'bg-white/50 border-gray-200/50'} border backdrop-blur-sm transform transition-all duration-300 hover:scale-105 hover:shadow-lg`}>
                    <div className="flex items-center justify-between mb-2">
                      <div className={`p-2 rounded-lg ${darkMode ? 'bg-green-900/50' : 'bg-green-100'}`}>
                        <svg className={`w-5 h-5 ${darkMode ? 'text-green-400' : 'text-green-600'}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                        </svg>
                      </div>
                      <span className={`text-xs font-medium ${darkMode ? 'text-blue-400' : 'text-blue-600'}`}>Complete</span>
                    </div>
                    <div className={`text-2xl sm:text-3xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'} mb-1`}>
                      {loading ? (
                        <div className="animate-pulse">
                          <div className={`h-8 w-16 ${darkMode ? 'bg-gray-700' : 'bg-gray-200'} rounded`}></div>
                        </div>
                      ) : (
                        dashboardStats.analyzedDocuments
                      )}
                    </div>
                    <div className={`text-xs sm:text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                      Documents Analyzed
                    </div>
                  </div>
                  
                  <div className={`p-4 sm:p-6 rounded-xl ${darkMode ? 'bg-gray-800/50 border-gray-700/50' : 'bg-white/50 border-gray-200/50'} border backdrop-blur-sm transform transition-all duration-300 hover:scale-105 hover:shadow-lg`}>
                    <div className="flex items-center justify-between mb-2">
                      <div className={`p-2 rounded-lg ${darkMode ? 'bg-red-900/50' : 'bg-red-100'}`}>
                        <svg className={`w-5 h-5 ${darkMode ? 'text-red-400' : 'text-red-600'}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L3.732 16.5c-.77.833.192 2.5 1.732 2.5z" />
                        </svg>
                      </div>
                      <span className={`text-xs font-medium ${darkMode ? 'text-orange-400' : 'text-orange-600'}`}>Found</span>
                    </div>
                    <div className={`text-2xl sm:text-3xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'} mb-1`}>
                      {loading ? (
                        <div className="animate-pulse">
                          <div className={`h-8 w-16 ${darkMode ? 'bg-gray-700' : 'bg-gray-200'} rounded`}></div>
                        </div>
                      ) : (
                        dashboardStats.identifiedThreats
                      )}
                    </div>
                    <div className={`text-xs sm:text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                      Threats Identified
                    </div>
                  </div>
                </div>
              </div>

              {/* Security Score & Integration Status */}
              <div className="mb-4 sm:mb-6 lg:mb-8">
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 sm:gap-6">
                  {/* Security Score Visualization */}
                  <div className={`p-4 sm:p-6 rounded-xl ${darkMode ? 'bg-gray-800/50 border-gray-700/50' : 'bg-white/50 border-gray-200/50'} border backdrop-blur-sm`}>
                    <h3 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'} mb-4`}>
                      Security Posture Score
                    </h3>
                        <div className="flex items-center justify-between mb-4">
                      <div className="flex-1">
                        <div className="flex items-center justify-between mb-2">
                          <span className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>
                            {recentAnalyses.length > 0 ? 'Average Security Score' : 'No Analysis Yet'}
                          </span>
                          <span className={`text-2xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                            {averageScore > 0 ? `${averageScore}/100` : '--'}
                          </span>
                        </div>
                        <div className="w-full bg-gray-200 rounded-full h-3 overflow-hidden">
                          <div 
                            className={`h-full rounded-full transition-all duration-1000 ease-out ${
                              averageScore > 0 ? 'bg-gradient-to-r from-red-500 via-yellow-500 to-green-500' : 'bg-gray-400'
                            }`} 
                            style={{ width: averageScore > 0 ? `${averageScore}%` : '0%' }}
                          ></div>
                        </div>
                      </div>
                      <div className={`ml-4 p-3 rounded-full ${
                        averageScore > 0 ? getScoreColor(averageScore) : 'bg-gray-200'
                      }`}>
                        <svg className={`w-6 h-6 ${
                          averageScore > 0 ? getScoreTextColor(averageScore) : 'text-gray-400'
                        }`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                        </svg>
                      </div>
                    </div>
                    {recentAnalyses.length > 0 ? (
                      <div className="grid grid-cols-3 gap-2 text-center">
                        <div>
                          <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>High</div>
                          <div className={`text-sm font-semibold ${darkMode ? 'text-red-400' : 'text-red-600'}`}>
                            {recentAnalyses.reduce((count, a) => count + (a.findings?.filter((f: any) => f.severity === 'high').length || 0), 0)}
                          </div>
                        </div>
                        <div>
                          <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>Medium</div>
                          <div className={`text-sm font-semibold ${darkMode ? 'text-yellow-400' : 'text-yellow-600'}`}>
                            {recentAnalyses.reduce((count, a) => count + (a.findings?.filter((f: any) => f.severity === 'medium').length || 0), 0)}
                          </div>
                        </div>
                        <div>
                          <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>Low</div>
                          <div className={`text-sm font-semibold ${darkMode ? 'text-green-400' : 'text-green-600'}`}>
                            {recentAnalyses.reduce((count, a) => count + (a.findings?.filter((f: any) => f.severity === 'low').length || 0), 0)}
                          </div>
                        </div>
                      </div>
                    ) : (
                      <div className={`text-center py-4 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                        <div className="text-sm">Upload a document to see security score</div>
                      </div>
                    )}
                  </div>

                  {/* Integration Status */}
                  <div className={`p-4 sm:p-6 rounded-xl ${darkMode ? 'bg-gray-800/50 border-gray-700/50' : 'bg-white/50 border-gray-200/50'} border backdrop-blur-sm`}>
                    <h3 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'} mb-4`}>
                      Connected Services
                    </h3>
                    <div className="space-y-3">
                      <div className="flex items-center justify-between p-2 rounded-lg ${darkMode ? 'bg-gray-700/50' : 'bg-gray-100'} hover:bg-opacity-70 transition-colors cursor-pointer">
                        <div className="flex items-center gap-3">
                          <div className={`w-8 h-8 rounded-lg ${darkMode ? 'bg-blue-900' : 'bg-blue-100'} flex items-center justify-center`}>
                            <span className="text-xs font-bold">C</span>
                          </div>
                          <div>
                            <div className={`text-sm font-medium ${darkMode ? 'text-white' : 'text-gray-900'}`}>Confluence</div>
                            <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>Knowledge base</div>
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
                          <span className={`text-xs ${darkMode ? 'text-green-400' : 'text-green-600'}`}>Connected</span>
                        </div>
                      </div>
                      
                      <div className="flex items-center justify-between p-2 rounded-lg ${darkMode ? 'bg-gray-700/50' : 'bg-gray-100'} hover:bg-opacity-70 transition-colors cursor-pointer">
                        <div className="flex items-center gap-3">
                          <div className={`w-8 h-8 rounded-lg ${darkMode ? 'bg-orange-900' : 'bg-orange-100'} flex items-center justify-center`}>
                            <span className="text-xs font-bold">J</span>
                          </div>
                          <div>
                            <div className={`text-sm font-medium ${darkMode ? 'text-white' : 'text-gray-900'}`}>JIRA</div>
                            <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>Issue tracking</div>
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
                          <span className={`text-xs ${darkMode ? 'text-green-400' : 'text-green-600'}`}>Connected</span>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              {/* Recent Activity Section */}
              <div className="mb-4 sm:mb-6 lg:mb-8">
                <ErrorBoundary darkMode={darkMode}>
                  <RecentActivity activities={recentActivity} darkMode={darkMode} />
                </ErrorBoundary>
              </div>

            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
