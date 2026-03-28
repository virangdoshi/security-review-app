'use client'

import { useState, useEffect } from 'react'
import { ArrowLeftIcon, CogIcon } from '@heroicons/react/24/outline'
import KnowledgeIntegrations from '@/components/KnowledgeIntegrations'
import Header from '@/components/Header'
import SidebarNavigation from '@/components/SidebarNavigation'
import BreadcrumbNav from '@/components/BreadcrumbNav'
import PageTransition from '@/components/PageTransition'
import { useDarkMode } from '@/contexts/DarkModeContext'
import { useRouter } from 'next/navigation'

export default function IntegrationsPage() {
  const router = useRouter()
  const { darkMode } = useDarkMode()
  const [mounted, setMounted] = useState(false)

  useEffect(() => {
    setMounted(true)
  }, [])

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
                      { label: 'Integrations', active: true }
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
                        <div className={`p-2 rounded-lg ${darkMode ? 'bg-cyan-900' : 'bg-cyan-100'}`}>
                          <CogIcon className={`h-5 w-5 ${darkMode ? 'text-cyan-400' : 'text-cyan-600'}`} />
                        </div>
                        <div>
                          <h1 className={`text-xl sm:text-2xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                            Knowledge Integrations
                          </h1>
                          <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                            Manage knowledge bases and integrations
                          </p>
                        </div>
                      </div>
                    </div>
                  </div>
                </PageTransition>
                <div className={`${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'} rounded-xl lg:rounded-2xl border shadow-lg overflow-hidden p-4 sm:p-6 lg:p-8`}>
                  <KnowledgeIntegrations />
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
