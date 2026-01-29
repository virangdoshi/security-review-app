'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { 
  ShieldCheckIcon,
  DocumentTextIcon,
  ChatBubbleLeftRightIcon,
  ChartBarIcon,
  ArrowUpTrayIcon,
  MagnifyingGlassIcon,
  LinkIcon,
  Cog6ToothIcon,
  FolderIcon,
  EyeIcon,
  Bars3Icon,
  XMarkIcon,
  QuestionMarkCircleIcon
} from '@heroicons/react/24/outline'
import { useDarkMode } from '@/contexts/DarkModeContext'
import { useNavigation } from '@/contexts/NavigationContext'

interface NavItem {
  id: string
  label: string
  href: string
  icon: React.ComponentType<{ className?: string }>
  badge?: number
  description?: string
}

const navigationItems: NavItem[] = [
  {
    id: 'dashboard',
    label: 'Dashboard',
    href: '/',
    icon: ShieldCheckIcon,
    description: 'Security overview and stats'
  },
  {
    id: 'analysis',
    label: 'Start a security review',
    href: '/app',
    icon: ChartBarIcon,
    description: 'Provide a document for review'
  },
  {
    id: 'documents',
    label: 'Documents',
    href: '/documents',
    icon: DocumentTextIcon,
    description: 'Document management'
  },
  {
    id: 'chat',
    label: 'AI Chat',
    href: '/chat',
    icon: ChatBubbleLeftRightIcon,
    description: 'AI security assistant'
  },
  {
    id: 'upload',
    label: 'Upload',
    href: '/upload',
    icon: ArrowUpTrayIcon,
    description: 'Upload new documents'
  },
  {
    id: 'search',
    label: 'Search',
    href: '/search',
    icon: MagnifyingGlassIcon,
    description: 'Search documents'
  },
  {
    id: 'integrations',
    label: 'Integrations',
    href: '/integrations',
    icon: LinkIcon,
    description: 'Connected services'
  },
  {
    id: 'reviews',
    label: 'Previous Reviews',
    href: '/reviews',
    icon: EyeIcon,
    description: 'Security reviews'
  },
  {
    id: 'metrics',
    label: 'Metrics',
    href: '/metrics',
    icon: ChartBarIcon,
    description: 'Performance metrics'
  },
  {
    id: 'settings',
    label: 'Settings',
    href: '/settings',
    icon: Cog6ToothIcon,
    description: 'Application settings'
  },
  {
    id: 'help',
    label: 'Help',
    href: '/help',
    icon: QuestionMarkCircleIcon,
    description: 'Documentation and support'
  }
]

interface SidebarNavigationProps {
  className?: string
}

export default function SidebarNavigation({ className = '' }: SidebarNavigationProps) {
  const router = useRouter()
  const { darkMode } = useDarkMode()
  const { isCollapsed, setIsCollapsed, isMobileOpen, setIsMobileOpen, activeItem } = useNavigation()
  const [mounted, setMounted] = useState(false)

  useEffect(() => {
    setMounted(true)
  }, [])

  const handleNavigation = (href: string) => {
    router.push(href)
    setIsMobileOpen(false)
  }

  const NavItemComponent = ({ item }: { item: NavItem }) => {
    const isActive = activeItem === item.id
    const Icon = item.icon

    return (
      <button
        onClick={() => handleNavigation(item.href)}
        className={`w-full flex items-center px-3 py-2.5 text-sm font-medium rounded-lg transition-all duration-200 group ${
          isActive
            ? darkMode
              ? 'bg-primary-600/20 text-primary-400 border-l-3 border-primary-400'
              : 'bg-primary-50 text-primary-600 border-l-3 border-primary-600'
            : darkMode
            ? 'text-gray-300 hover:bg-gray-700/50 hover:text-white'
            : 'text-gray-700 hover:bg-gray-100 hover:text-gray-900'
        }`}
        title={isCollapsed ? item.label : undefined}
      >
        <Icon className={`flex-shrink-0 w-5 h-5 ${isActive ? 'text-primary-500' : ''}`} />
        
        {!isCollapsed && (
          <div className="ml-3 flex-1 text-left">
            <div className="font-medium">{item.label}</div>
            {!isCollapsed && item.description && (
              <div className={`text-xs mt-0.5 ${isActive ? 'text-primary-400' : darkMode ? 'text-gray-500' : 'text-gray-500'}`}>
                {item.description}
              </div>
            )}
          </div>
        )}
        
        {item.badge && !isCollapsed && (
          <span className={`ml-auto inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${
            isActive
              ? 'bg-primary-500 text-white'
              : darkMode
              ? 'bg-gray-600 text-gray-200'
              : 'bg-gray-200 text-gray-600'
          }`}>
            {item.badge}
          </span>
        )}
      </button>
    )
  }

  const sidebarContent = (
    <div className={`flex flex-col h-full ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'} border-r ${className}`}>
      {/* Logo and Brand */}
      <div className={`flex items-center justify-between p-4 border-b ${darkMode ? 'border-gray-700' : 'border-gray-200'}`}>
        <div className={`flex items-center min-w-0 flex-1 ${isCollapsed ? 'justify-center' : ''}`}>
          <ShieldCheckIcon className={`h-6 w-6 lg:h-7 lg:w-7 ${darkMode ? 'text-primary-400' : 'text-primary-600'} flex-shrink-0`} />
          {!isCollapsed && (
            <h1 className={`ml-2 text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'} truncate`}>
              Security Review
            </h1>
          )}
        </div>
        
        {/* Desktop Collapse Toggle */}
        <button
          onClick={() => setIsCollapsed(!isCollapsed)}
          className={`hidden lg:flex p-1.5 rounded-lg transition-colors duration-200 ${
            darkMode 
              ? 'hover:bg-gray-700 text-gray-400 hover:text-gray-300' 
              : 'hover:bg-gray-100 text-gray-500 hover:text-gray-700'
          }`}
          title={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          <Bars3Icon className="w-4 h-4" />
        </button>
        
        {/* Mobile Close Toggle */}
        <button
          onClick={() => setIsMobileOpen(false)}
          className={`lg:hidden p-1.5 rounded-lg transition-colors duration-200 ${
            darkMode 
              ? 'hover:bg-gray-700 text-gray-400 hover:text-gray-300' 
              : 'hover:bg-gray-100 text-gray-500 hover:text-gray-700'
          }`}
          title="Close menu"
        >
          <XMarkIcon className="w-4 h-4" />
        </button>
      </div>

      {/* Navigation Items */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {navigationItems.map((item) => (
          <NavItemComponent key={item.id} item={item} />
        ))}
      </nav>

      {/* Bottom Section */}
      <div className={`p-3 border-t ${darkMode ? 'border-gray-700' : 'border-gray-200'}`}>
        <button
          onClick={() => handleNavigation('/settings')}
          className={`w-full flex items-center px-3 py-2.5 text-sm font-medium rounded-lg transition-all duration-200 ${
            darkMode
              ? 'text-gray-300 hover:bg-gray-700/50 hover:text-white'
              : 'text-gray-700 hover:bg-gray-100 hover:text-gray-900'
          }`}
          title={isCollapsed ? 'Settings' : undefined}
        >
          <Cog6ToothIcon className="flex-shrink-0 w-5 h-5" />
          {!isCollapsed && (
            <span className="ml-3">Settings</span>
          )}
        </button>
        
        <button
          onClick={() => handleNavigation('/help')}
          className={`w-full flex items-center px-3 py-2.5 text-sm font-medium rounded-lg transition-all duration-200 ${
            darkMode
              ? 'text-gray-300 hover:bg-gray-700/50 hover:text-white'
              : 'text-gray-700 hover:bg-gray-100 hover:text-gray-900'
          }`}
          title={isCollapsed ? 'Help' : undefined}
        >
          <QuestionMarkCircleIcon className="flex-shrink-0 w-5 h-5" />
          {!isCollapsed && (
            <span className="ml-3">Help</span>
          )}
        </button>
      </div>
    </div>
  )

  return (
    <>
      {/* Mobile Overlay */}
      {isMobileOpen && (
        <div 
          className="fixed inset-0 bg-black/50 z-40 lg:hidden"
          onClick={() => setIsMobileOpen(false)}
        />
      )}

      {/* Mobile Sidebar */}
      <div className={`fixed inset-y-0 left-0 z-50 w-64 transform transition-transform duration-300 ease-in-out lg:hidden ${
        isMobileOpen ? 'translate-x-0' : '-translate-x-full'
      }`}>
        {sidebarContent}
      </div>

      {/* Desktop Sidebar */}
      <div className={`hidden lg:flex lg:flex-shrink-0 ${isCollapsed ? 'lg:w-16' : 'lg:w-64'} transition-all duration-300`}>
        {sidebarContent}
      </div>

      {/* Mobile Menu Button */}
      <button
        onClick={() => setIsMobileOpen(true)}
        className={`lg:hidden fixed bottom-4 right-4 p-3 rounded-full shadow-lg z-30 transition-all duration-200 ${
          darkMode 
            ? 'bg-primary-600 text-white hover:bg-primary-700' 
            : 'bg-primary-500 text-white hover:bg-primary-600'
        }`}
        title="Open menu"
      >
        <Bars3Icon className="w-6 h-6" />
      </button>
    </>
  )
}
