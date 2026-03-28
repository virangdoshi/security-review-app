'use client'

import { useState } from 'react'
import { 
  BookOpenIcon,
  QuestionMarkCircleIcon,
  ChatBubbleLeftRightIcon,
  DocumentTextIcon,
  ShieldCheckIcon,
  Cog6ToothIcon,
  ArrowTopRightOnSquareIcon,
  EnvelopeIcon,
  PhoneIcon
} from '@heroicons/react/24/outline'
import { useDarkMode } from '@/contexts/DarkModeContext'
import Header from '@/components/Header'
import SidebarNavigation from '@/components/SidebarNavigation'

interface HelpCategory {
  id: string
  title: string
  description: string
  icon: React.ComponentType<{ className?: string }>
  items: HelpItem[]
}

interface HelpItem {
  title: string
  description: string
  action?: string
  external?: boolean
}

const helpCategories: HelpCategory[] = [
  {
    id: 'getting-started',
    title: 'Getting Started',
    description: 'Learn the basics of Security Design Review Assistant',
    icon: BookOpenIcon,
    items: [
      {
        title: 'Quick Start Guide',
        description: 'Get up and running in 5 minutes with our step-by-step guide',
        action: '/docs/QUICK_START.md'
      },
      {
        title: 'First Security Review',
        description: 'Learn how to perform your first security analysis',
        action: '/documents'
      },
      {
        title: 'Understanding the Dashboard',
        description: 'Tour the main dashboard and key features',
        action: '/'
      },
      {
        title: 'Upload Documents',
        description: 'How to upload and prepare documents for analysis',
        action: '/documents'
      }
    ]
  },
  {
    id: 'features',
    title: 'Features & Functionality',
    description: 'Explore the powerful features of our platform',
    icon: ShieldCheckIcon,
    items: [
      {
        title: 'Security Analysis',
        description: 'Comprehensive threat modeling and security analysis',
        action: '/documents'
      },
      {
        title: 'AI assistant (StackAI)',
        description: 'Primary security assistant — embedded managed chat',
        action: '/managed-chat'
      },
      {
        title: 'In-app review chat',
        description: 'Optional: ask questions grounded in a completed analysis',
        action: '/chat'
      },
      {
        title: 'Document Search',
        description: 'Search through your analyzed documents',
        action: '/documents'
      },
      {
        title: 'Integration Setup',
        description: 'Connect Confluence, Notion, and other services',
        action: '/integrations'
      },
      {
        title: 'Custom Knowledge Sources',
        description: 'Add your own security standards and policies',
        action: '/settings'
      }
    ]
  },
  {
    id: 'documentation',
    title: 'Documentation',
    description: 'Comprehensive documentation and guides',
    icon: DocumentTextIcon,
    items: [
      {
        title: 'User Guide',
        description: 'Complete user manual and feature documentation',
        action: '/docs/USER_GUIDE.md'
      },
      {
        title: 'API Reference',
        description: 'REST API documentation for developers',
        action: '/docs/API_REFERENCE.md'
      },
      {
        title: 'Security Analysis Guide',
        description: 'Understanding security analysis features',
        action: '/docs/SECURITY_ANALYSIS_GUIDE.md'
      },
      {
        title: 'Integration Guides',
        description: 'Setup guides for external integrations',
        action: '/docs/KNOWLEDGE_BASE_SETUP.md'
      }
    ]
  },
  {
    id: 'troubleshooting',
    title: 'Troubleshooting & Support',
    description: 'Get help with common issues and contact support',
    icon: ChatBubbleLeftRightIcon,
    items: [
      {
        title: 'FAQ',
        description: 'Frequently asked questions and answers',
        action: '/docs/FAQ.md'
      },
      {
        title: 'Common Issues',
        description: 'Solutions to common problems and errors',
        action: '/docs/TROUBLESHOOTING.md'
      },
      {
        title: 'Contact Support',
        description: 'Get help from our support team',
        action: 'mailto:support@securityreview.com'
      },
      {
        title: 'Report a Bug',
        description: 'Report bugs or request new features',
        action: 'mailto:dev@securityreview.com'
      }
    ]
  }
]

const quickActions = [
  {
    title: 'Start New Analysis',
    description: 'Begin a security review of your document',
    action: '/documents',
    icon: ShieldCheckIcon
  },
  {
    title: 'View Documentation',
    description: 'Read the complete user guide',
    action: '/docs/USER_GUIDE.md',
    icon: BookOpenIcon
  },
  {
    title: 'AI assistant',
    description: 'Open the primary StackAI security assistant',
    action: '/managed-chat',
    icon: ChatBubbleLeftRightIcon
  },
  {
    title: 'Configure Settings',
    description: 'Manage your preferences and integrations',
    action: '/settings',
    icon: Cog6ToothIcon
  }
]

export default function HelpPage() {
  const { darkMode } = useDarkMode()
  const [expandedCategory, setExpandedCategory] = useState<string | null>('getting-started')
  const [searchQuery, setSearchQuery] = useState('')

  const handleAction = (action: string, external?: boolean) => {
    if (external || action.startsWith('mailto:') || action.startsWith('http')) {
      window.open(action, '_blank')
    } else if (action.startsWith('/docs/')) {
      // For documentation links, open in new tab
      window.open(action, '_blank')
    } else {
      // For internal navigation, use Next.js router
      window.location.href = action
    }
  }

  const filteredCategories = helpCategories.map(category => ({
    ...category,
    items: category.items.filter(item =>
      item.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      item.description.toLowerCase().includes(searchQuery.toLowerCase())
    )
  })).filter(category =>
    category.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
    category.description.toLowerCase().includes(searchQuery.toLowerCase()) ||
    category.items.length > 0
  )

  return (
    <div className={`min-h-screen ${darkMode ? 'bg-gray-900' : 'bg-gray-50'}`}>
      <div className="flex h-screen overflow-hidden">
        <SidebarNavigation />
        <div className="flex-1 flex flex-col overflow-hidden">
          <Header />
          <div className="flex-1 overflow-y-auto">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
              <div className="mb-8">
                <div className="flex items-center space-x-3 mb-4">
                  <QuestionMarkCircleIcon className={`w-8 h-8 ${darkMode ? 'text-primary-400' : 'text-primary-600'}`} />
                  <h1 className={`text-3xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    Help & Support
                  </h1>
                </div>
                <p className={`text-lg ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>
                  Find answers to your questions and learn how to make the most of Security Design Review Assistant
                </p>
              </div>
              <div className="mb-8">
                <div className="relative max-w-md">
                  <input
                    type="text"
                    placeholder="Search for help..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    className={`w-full px-4 py-2 pl-10 rounded-lg border ${
                      darkMode 
                        ? 'bg-gray-800 border-gray-700 text-white placeholder-gray-400' 
                        : 'bg-white border-gray-300 text-gray-900 placeholder-gray-500'
                    } focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent`}
                  />
                  <QuestionMarkCircleIcon className={`absolute left-3 top-2.5 w-5 h-5 ${darkMode ? 'text-gray-400' : 'text-gray-400'}`} />
                </div>
              </div>
              <div className="mb-8">
                <h2 className={`text-xl font-semibold mb-4 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  Quick Actions
                </h2>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                  {quickActions.map((action) => {
                    const Icon = action.icon
                    return (
                      <button
                        key={action.title}
                        onClick={() => handleAction(action.action)}
                        className={`p-4 rounded-lg border text-left transition-all duration-200 ${
                          darkMode
                            ? 'bg-gray-800 border-gray-700 hover:bg-gray-700 hover:border-primary-500'
                            : 'bg-white border-gray-200 hover:bg-gray-50 hover:border-primary-300'
                        }`}
                      >
                        <Icon className={`w-6 h-6 mb-2 ${darkMode ? 'text-primary-400' : 'text-primary-600'}`} />
                        <h3 className={`font-medium mb-1 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                          {action.title}
                        </h3>
                        <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                          {action.description}
                        </p>
                      </button>
                    )
                  })}
                </div>
              </div>
              <div className="space-y-6">
                <h2 className={`text-xl font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  Help Categories
                </h2>
                {filteredCategories.map((category) => {
            const Icon = category.icon
            const isExpanded = expandedCategory === category.id
            
            return (
              <div
                key={category.id}
                className={`rounded-lg border overflow-hidden ${
                  darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
                }`}
              >
                <button
                  onClick={() => setExpandedCategory(isExpanded ? null : category.id)}
                  className={`w-full px-6 py-4 flex items-center justify-between text-left transition-colors ${
                    darkMode ? 'hover:bg-gray-700' : 'hover:bg-gray-50'
                  }`}
                >
                  <div className="flex items-center space-x-3">
                    <Icon className={`w-6 h-6 ${darkMode ? 'text-primary-400' : 'text-primary-600'}`} />
                    <div>
                      <h3 className={`font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                        {category.title}
                      </h3>
                      <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                        {category.description}
                      </p>
                    </div>
                  </div>
                  <div className={`transform transition-transform duration-200 ${
                    isExpanded ? 'rotate-180' : ''
                  }`}>
                    <svg className={`w-5 h-5 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                    </svg>
                  </div>
                </button>
                
                {isExpanded && (
                  <div className={`px-6 pb-4 space-y-3 ${darkMode ? 'border-gray-700' : 'border-gray-200'} border-t`}>
                    {category.items.map((item, index) => (
                      <div
                        key={index}
                        className={`p-3 rounded-lg border cursor-pointer transition-all duration-200 ${
                          darkMode
                            ? 'bg-gray-700/50 border-gray-600 hover:bg-gray-700'
                            : 'bg-gray-50 border-gray-200 hover:bg-gray-100'
                        }`}
                        onClick={() => item.action && handleAction(item.action, item.external)}
                      >
                        <div className="flex items-center justify-between">
                          <div className="flex-1">
                            <h4 className={`font-medium ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                              {item.title}
                            </h4>
                            <p className={`text-sm mt-1 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                              {item.description}
                            </p>
                          </div>
                          {(item.external || item.action?.startsWith('mailto:') || item.action?.startsWith('http')) && (
                            <ArrowTopRightOnSquareIcon className={`w-4 h-4 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`} />
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
                )
              })}
              </div>
              <div className={`mt-8 p-6 rounded-lg border ${
                darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
              }`}>
                <div className="flex items-center space-x-3 mb-4">
                  <ChatBubbleLeftRightIcon className={`w-6 h-6 ${darkMode ? 'text-primary-400' : 'text-primary-600'}`} />
                  <h3 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    Still need help?
                  </h3>
                </div>
                <p className={`mb-4 ${darkMode ? 'text-gray-300' : 'text-gray-600'}`}>
                  Can't find what you're looking for? Our support team is here to help.
                </p>
                <div className="flex flex-col sm:flex-row gap-3">
                  <button
                    onClick={() => handleAction('mailto:support@securityreview.com')}
                    className={`flex items-center justify-center space-x-2 px-4 py-2 rounded-lg transition-colors ${
                      darkMode
                        ? 'bg-primary-600 text-white hover:bg-primary-700'
                        : 'bg-primary-500 text-white hover:bg-primary-600'
                    }`}
                  >
                    <EnvelopeIcon className="w-4 h-4" />
                    <span>Email Support</span>
                  </button>
                  <button
                    onClick={() => handleAction('/managed-chat')}
                    className={`flex items-center justify-center space-x-2 px-4 py-2 rounded-lg border transition-colors ${
                      darkMode
                        ? 'border-gray-600 text-gray-300 hover:bg-gray-700'
                        : 'border-gray-300 text-gray-700 hover:bg-gray-50'
                    }`}
                  >
                    <ChatBubbleLeftRightIcon className="w-4 h-4" />
                    <span>Open AI assistant</span>
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
