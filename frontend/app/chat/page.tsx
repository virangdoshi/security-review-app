'use client'

import { useState, useEffect } from 'react'
import { useSearchParams } from 'next/navigation'
import Link from 'next/link'
import { ArrowLeftIcon, ChatBubbleLeftRightIcon } from '@heroicons/react/24/outline'
import ChatInterface from '@/components/ChatInterface'
import Header from '@/components/Header'
import SidebarNavigation from '@/components/SidebarNavigation'
import BreadcrumbNav from '@/components/BreadcrumbNav'
import PageTransition from '@/components/PageTransition'
import { useDarkMode } from '@/contexts/DarkModeContext'
import { useRouter } from 'next/navigation'
import { Analysis } from '@/types'

export default function ChatPage() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const { darkMode } = useDarkMode()
  const [mounted, setMounted] = useState(false)
  const [currentAnalysis, setCurrentAnalysis] = useState<Analysis | null>(null)

  useEffect(() => {
    setMounted(true)
    const analysisId = searchParams.get('analysisId')
    if (analysisId) {
      fetchAnalysis(analysisId)
    }
  }, [searchParams])

  const fetchAnalysis = async (analysisId: string) => {
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/analysis/analyze/${analysisId}`)
      if (response.ok) {
        const analysis = await response.json()
        setCurrentAnalysis(analysis)
      }
    } catch (error) {
      console.error('Error fetching analysis:', error)
    }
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
                      { label: 'In-app chat', active: true }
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
                        <div className={`p-2 rounded-lg ${darkMode ? 'bg-blue-900' : 'bg-blue-100'}`}>
                          <ChatBubbleLeftRightIcon className={`h-5 w-5 ${darkMode ? 'text-blue-400' : 'text-blue-600'}`} />
                        </div>
                        <div>
                          <h1 className={`text-xl sm:text-2xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                            In-app chat
                          </h1>
                          <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                            Optional: questions grounded in a completed analysis. Primary assistant:{' '}
                            <Link href="/managed-chat" className="font-medium text-primary-600 hover:underline dark:text-primary-400">
                              AI assistant
                            </Link>
                            .
                          </p>
                        </div>
                      </div>
                    </div>
                  </div>
                </PageTransition>
                <div className={`${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'} rounded-xl lg:rounded-2xl border shadow-lg overflow-hidden p-4 sm:p-6 lg:p-8`}>
                  <div className={`mb-6 rounded-lg border p-4 ${darkMode ? 'border-primary-800 bg-primary-950/30' : 'border-primary-200 bg-primary-50'}`}>
                    <p className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                      Prefer the{' '}
                      <Link href="/managed-chat" className="font-medium text-primary-600 hover:underline dark:text-primary-400">
                        AI assistant
                      </Link>{' '}
                      (StackAI) for general security help. Use this page when you want answers tied to a specific review&apos;s data.
                    </p>
                  </div>
                  {currentAnalysis ? (
                    <ChatInterface analysis={currentAnalysis} darkMode={darkMode} />
                  ) : (
                    <div className="text-center py-12">
                      <ChatBubbleLeftRightIcon className={`h-12 w-12 mx-auto mb-4 ${darkMode ? 'text-gray-600' : 'text-gray-400'}`} />
                      <h3 className={`text-lg font-medium mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                        No Analysis Selected
                      </h3>
                      <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} mb-6`}>
                        Please complete a security analysis to start chatting
                      </p>
                      <button
                        onClick={() => router.push('/documents')}
                        className={`px-4 py-2 rounded-lg ${darkMode ? 'bg-primary-600 hover:bg-primary-700' : 'bg-primary-500 hover:bg-primary-600'} text-white transition-colors`}
                      >
                        Start Analysis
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
