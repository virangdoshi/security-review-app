'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { 
  DocumentTextIcon,
  ShieldCheckIcon,
  ChatBubbleLeftRightIcon,
  CheckCircleIcon,
  ClockIcon,
  CogIcon,
} from '@heroicons/react/24/outline'

export interface SidebarProps {
  activeTab: 'upload-document' | 'analysis' | 'chat' | 'knowledge' | 'metrics' | 'settings' | 'previous-reviews'
  onTabChange?: (tab: 'upload-document' | 'analysis' | 'chat' | 'knowledge' | 'metrics' | 'settings' | 'previous-reviews') => void
  currentDocument?: any
  currentAnalysis?: any
  darkMode?: boolean
  sidebarOpen?: boolean
  setSidebarOpen?: (open: boolean) => void
  useRouting?: boolean
}

export default function Sidebar({ activeTab, onTabChange, currentDocument, currentAnalysis, darkMode = false, sidebarOpen = false, setSidebarOpen, useRouting = false }: SidebarProps) {
  const router = useRouter()
  
  const handleNavigation = (tab: string) => {
    if (useRouting) {
      // Use URL routing
      const routeMap: Record<string, string> = {
        'upload-document': '/upload',
        'analysis': '/analysis',
        'chat': '/managed-chat',
        'knowledge': '/integrations',
        'metrics': '/metrics',
        'settings': '/settings',
        'previous-reviews': '/reviews'
      }
      router.push(routeMap[tab] || '/')
    } else if (onTabChange) {
      // Use state-based navigation
      onTabChange(tab as any)
    }
  }
  const menuSections = [
    {
      title: 'Step 1: Choose Your Document',
      items: [
        {
          id: 'upload-document' as const,
          label: 'Upload Document',
          icon: DocumentTextIcon,
          description: 'Upload security documents for analysis'
        }
      ]
    },
    {
      title: 'Step 2: Review & Analyze',
      items: [
        {
          id: 'analysis' as const,
          label: 'Security Analysis',
          icon: ShieldCheckIcon,
          description: 'View automated security analysis results',
          disabled: !currentDocument
        },
        {
          id: 'chat' as const,
          label: 'AI assistant',
          icon: ChatBubbleLeftRightIcon,
          description: 'StackAI assistant for follow-up questions',
          disabled: !currentAnalysis
        }
      ]
    },
    {
      title: 'Previous Reviews',
      items: [
        {
          id: 'previous-reviews' as const,
          label: 'Previous Reviews',
          icon: DocumentTextIcon,
          description: 'Review past security analyses and reports'
        }
      ]
    },
    {
      title: 'Tools & Settings',
      items: [
        {
          id: 'knowledge' as const,
          label: 'Integrations',
          icon: DocumentTextIcon,
          description: 'Manage knowledge integrations'
        },
        {
          id: 'settings' as const,
          label: 'Settings',
          icon: CogIcon,
          description: 'Configure LLM provider and system settings'
        },
        {
          id: 'metrics' as const,
          label: 'Metrics & Trends',
          icon: DocumentTextIcon,
          description: 'View security metrics and trends'
        }
      ]
    }
  ]

  return (
    <div className={`
      ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'}
      lg:translate-x-0
      fixed lg:relative
      top-16 lg:top-0
      left-0
      right-0 lg:right-auto
      start-0
      h-[calc(100vh-4rem)] lg:h-auto
      max-h-[calc(100vh-4rem)] lg:max-h-none
      w-full lg:w-auto
      flex-shrink-0
      ${darkMode ? 'bg-gray-800/95 backdrop-blur-xl border-gray-700/50' : 'bg-white/95 backdrop-blur-xl border-gray-200/50'}
      rounded-none lg:rounded-2xl shadow-2xl lg:shadow-xl
      p-4 lg:p-6
      overflow-y-auto
      overflow-x-hidden
      transition-all duration-300 ease-in-out
      z-40
      border-t lg:border lg:border-l-0 lg:border-t-0 lg:border-r lg:border-b
      lg:will-change-scroll
      lg:scrollbar-thin lg:scrollbar-thumb-gray-300 lg:scrollbar-track-transparent
    `}>
      <div>
        <h2 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'} mb-4`}>Navigation</h2>
        
        <nav className="space-y-6">
          {menuSections.map((section, index) => (
            <div key={section.title}>
              <div className={`text-sm font-bold uppercase tracking-wide mb-3 bg-gradient-to-r from-primary-600 to-primary-700 bg-clip-text text-transparent ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                {section.title}
              </div>
              <div className="space-y-1">
                {section.items.map((item) => {
                  const Icon = item.icon
                  const isActive = activeTab === item.id
                  const isDisabled = 'disabled' in item ? item.disabled : false
                  
                  return (
                    <div key={item.id}>
                      <button
                        onClick={() => {
                          if (!isDisabled) {
                            handleNavigation(item.id)
                            if (setSidebarOpen) setSidebarOpen(false) // Close sidebar on mobile after selection
                          }
                        }}
                        disabled={isDisabled}
                        className={`
                          w-full flex items-start space-x-2 px-3 py-2 rounded-lg text-left transition-all duration-200
                          ${isActive 
                            ? `${darkMode ? 'bg-primary-600 text-white border-l-4 border-primary-400' : 'bg-primary-50 text-primary-700 border-l-4 border-primary-600'}` 
                            : isDisabled
                            ? 'text-gray-400 cursor-not-allowed'
                            : `${darkMode ? 'text-gray-300 hover:bg-gray-700 hover:text-white' : 'text-gray-700 hover:bg-gray-50 hover:text-gray-900'}`
                          }
                        `}
                      >
                        <Icon className="h-4 w-4 mt-0.5 flex-shrink-0" />
                        <div className="flex-1 min-w-0">
                          <div className="font-medium text-sm">{item.label}</div>
                          <div className="text-xs mt-1 opacity-75">{item.description}</div>
                          {currentDocument && item.id === 'analysis' && (
                            <div className="flex items-center mt-2 text-xs">
                              <CheckCircleIcon className="h-3 w-3 mr-1 text-green-500" />
                              Document ready
                            </div>
                          )}
                          {currentAnalysis && item.id === 'chat' && (
                            <div className="flex items-center mt-2 text-xs">
                              <CheckCircleIcon className="h-3 w-3 mr-1 text-green-500" />
                              Analysis complete
                            </div>
                          )}
                        </div>
                      </button>
                    </div>
                  )
                })}
              </div>
              {index < menuSections.length - 1 && (
                <div className="border-t border-gray-200 mt-6 pt-6"></div>
              )}
            </div>
          ))}
        </nav>

        {/* Status Section */}
        <div className="mt-8 pt-6 border-t border-gray-200">
          <h3 className={`text-sm font-medium mb-4 ${darkMode ? 'text-white' : 'text-gray-900'}`}>Status</h3>
          <div className="space-y-3">
            <div className="flex items-center space-x-2">
              <div className="h-2 w-2 bg-green-400 rounded-full animate-pulse"></div>
              <span className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>System Active</span>
            </div>
            {currentDocument && (
              <div className="flex items-center space-x-2">
                <CheckCircleIcon className="h-4 w-4 text-green-500" />
                <span className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>Document uploaded</span>
              </div>
            )}
            {currentAnalysis && (
              <div className="flex items-center space-x-2">
                <CheckCircleIcon className="h-4 w-4 text-green-500" />
                <span className={`text-sm ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>Analysis complete</span>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
