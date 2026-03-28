'use client'

import { createContext, useContext, useState, useEffect, ReactNode } from 'react'
import { usePathname } from 'next/navigation'

interface NavigationContextType {
  isCollapsed: boolean
  setIsCollapsed: (collapsed: boolean) => void
  isMobileOpen: boolean
  setIsMobileOpen: (open: boolean) => void
  activeItem: string
  breadcrumbItems: Array<{ label: string; href?: string; active?: boolean }>
  setBreadcrumbItems: (items: Array<{ label: string; href?: string; active?: boolean }>) => void
}

const NavigationContext = createContext<NavigationContextType | undefined>(undefined)

export function useNavigation() {
  const context = useContext(NavigationContext)
  if (context === undefined) {
    throw new Error('useNavigation must be used within a NavigationProvider')
  }
  return context
}

interface NavigationProviderProps {
  children: ReactNode
}

export default function NavigationProvider({ children }: NavigationProviderProps) {
  const pathname = usePathname()
  const [isCollapsed, setIsCollapsed] = useState(false)
  const [isMobileOpen, setIsMobileOpen] = useState(false)
  const [activeItem, setActiveItem] = useState('')
  const [breadcrumbItems, setBreadcrumbItems] = useState<Array<{ label: string; href?: string; active?: boolean }>>([])

  // Update active item based on pathname
  useEffect(() => {
    const pathSegments = pathname.split('/').filter(Boolean)
    const mainSection = pathSegments[0] || ''
    
    // Map paths to navigation items
    const pathToItemMap: Record<string, string> = {
      '': 'dashboard',
      'app': 'analysis',
      'documents': 'analysis',
      'chat': 'managed-chat',
      'managed-chat': 'managed-chat',
      'upload': 'upload',
      'search': 'search',
      'fetch': 'analysis',
      'integrations': 'integrations',
      'review': 'reviews',
      'reviews': 'reviews',
      'metrics': 'metrics',
      'settings': 'settings',
      'help': 'help'
    }
    
    let item = pathToItemMap[mainSection] || 'dashboard'
    if (mainSection === 'documents' && pathSegments[1] === 'indexed') {
      item = 'documents-list'
    }
    setActiveItem(item)
    
    // Generate breadcrumb items
    const items: Array<{ label: string; href?: string; active?: boolean }> = [{ label: 'Home', href: '/' }]
    
    if (mainSection && mainSection !== '') {
      const sectionLabels: Record<string, string> = {
        'app': 'Documents',
        'documents': 'Documents',
        'chat': 'AI assistant',
        'managed-chat': 'AI assistant',
        'upload': 'Documents',
        'search': 'Documents',
        'fetch': 'Documents',
        'integrations': 'Integrations',
        'review': 'Reviews',
        'reviews': 'Reviews',
        'metrics': 'Metrics',
        'settings': 'Settings',
        'help': 'Help'
      }
      
      const href = mainSection === '' ? undefined : `/${mainSection}`
      const sectionLabel = mainSection ? sectionLabels[mainSection] : undefined
      const label = sectionLabel || (mainSection ? mainSection.charAt(0).toUpperCase() + mainSection.slice(1) : 'Home')
      
      const breadcrumbItem: { label: string; href?: string; active?: boolean } = {
        label,
        active: true
      }
      
      if (href) {
        breadcrumbItem.href = href
      }
      
      items.push(breadcrumbItem)
    }
    
    setBreadcrumbItems(items)
  }, [pathname])

  const value = {
    isCollapsed,
    setIsCollapsed,
    isMobileOpen,
    setIsMobileOpen,
    activeItem,
    breadcrumbItems,
    setBreadcrumbItems
  }

  return (
    <NavigationContext.Provider value={value}>
      {children}
    </NavigationContext.Provider>
  )
}
