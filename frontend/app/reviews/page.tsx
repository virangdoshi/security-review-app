'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useDarkMode } from '@/contexts/DarkModeContext'
import Header from '@/components/Header'
import SidebarNavigation from '@/components/SidebarNavigation'
import PreviousReviews from '@/components/PreviousReviews'
import ErrorBoundary from '@/components/ErrorBoundary'

export default function ReviewsPage() {
  const router = useRouter()
  const { darkMode } = useDarkMode()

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
              {/* Exact header structure from /app/app/page.tsx */}
              <div className="mb-3 sm:mb-4 lg:mb-6">
                <div className={`mb-3 sm:mb-4 lg:mb-6 p-4 sm:p-6 lg:p-8 rounded-xl lg:rounded-2xl ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'} border shadow-sm transform transition-all duration-300 hover:shadow-md`}>
                  <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
                    <div className="flex-1 min-w-0">
                      <p className={`text-sm sm:text-base lg:text-lg ${darkMode ? 'text-gray-400' : 'text-gray-600'} transition-all duration-300 break-words`}>
                        Review past security analyses and reports
                      </p>
                    </div>
                  </div>
                </div>
              </div>

              {/* Exact content structure from /app/app/page.tsx */}
              <div className={`${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'} rounded-xl lg:rounded-2xl border shadow-lg overflow-hidden p-4 sm:p-6 lg:p-8 transform transition-all duration-300 hover:shadow-xl`}>
                <div className="transition-all duration-500 ease-out w-full overflow-x-hidden">
                  <div className="animate-slide-in-right w-full">
                    <PreviousReviews
                      darkMode={darkMode}
                      onAnalysisSelected={(analysis) => {
                        router.push(`/reviews/${analysis.analysis_id}`)
                      }}
                    />
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}