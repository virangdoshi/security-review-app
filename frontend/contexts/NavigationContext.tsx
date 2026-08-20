'use client'

import {
  createContext,
  useContext,
  useMemo,
  useState,
  useEffect,
  ReactNode,
  useCallback,
} from 'react'
import { usePathname } from 'next/navigation'

type BreadcrumbItem = { label: string; href?: string; active?: boolean }

interface NavigationContextType {
  isCollapsed: boolean
  setIsCollapsed: (collapsed: boolean) => void
  isMobileOpen: boolean
  setIsMobileOpen: (open: boolean) => void
  activeItem: string
  breadcrumbItems: BreadcrumbItem[]
  setBreadcrumbItems: (items: BreadcrumbItem[]) => void
}

const NavigationContext = createContext<NavigationContextType | undefined>(
  undefined
)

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

const PATH_TO_ITEM: Record<string, string> = {
  '': 'dashboard',
  app: 'analysis',
  analysis: 'analysis',
  documents: 'analysis',
  chat: 'managed-chat',
  'managed-chat': 'managed-chat',
  upload: 'upload',
  search: 'search',
  fetch: 'analysis',
  integrations: 'integrations',
  review: 'reviews',
  reviews: 'reviews',
  metrics: 'metrics',
  settings: 'settings',
  help: 'help',
}

const SECTION_LABELS: Record<string, string> = {
  app: 'Documents',
  documents: 'Documents',
  chat: 'AI assistant',
  'managed-chat': 'AI assistant',
  upload: 'Documents',
  search: 'Documents',
  fetch: 'Documents',
  integrations: 'Integrations',
  review: 'Reviews',
  reviews: 'Reviews',
  metrics: 'Metrics',
  settings: 'Settings',
  help: 'Help',
}

function resolveActiveItem(pathname: string): string {
  const pathSegments = pathname.split('/').filter(Boolean)
  const mainSection = pathSegments[0] || ''
  let item = PATH_TO_ITEM[mainSection] || 'dashboard'
  if (mainSection === 'documents' && pathSegments[1] === 'indexed') {
    item = 'documents-list'
  }
  return item
}

function resolveBreadcrumbs(pathname: string): BreadcrumbItem[] {
  const pathSegments = pathname.split('/').filter(Boolean)
  const mainSection = pathSegments[0] || ''
  const items: BreadcrumbItem[] = [{ label: 'Home', href: '/' }]

  if (!mainSection) return items

  const href = `/${mainSection}`
  const label =
    SECTION_LABELS[mainSection] ||
    mainSection.charAt(0).toUpperCase() + mainSection.slice(1)

  items.push({ label, href, active: true })
  return items
}

export default function NavigationProvider({
  children,
}: NavigationProviderProps) {
  const pathname = usePathname() || '/'
  const [isCollapsed, setIsCollapsed] = useState(false)
  const [isMobileOpen, setIsMobileOpen] = useState(false)
  const [navReady, setNavReady] = useState(false)
  const [breadcrumbOverride, setBreadcrumbOverride] = useState<
    BreadcrumbItem[] | null
  >(null)

  // usePathname() can differ between SSR and the first client paint (e.g. empty
  // on server, /reviews/... on client). Defer active highlighting until mount
  // so hydration markup matches, then apply the real route.
  useEffect(() => {
    setNavReady(true)
  }, [])

  const resolvedItem = useMemo(() => resolveActiveItem(pathname), [pathname])
  const activeItem = navReady ? resolvedItem : ''

  const derivedBreadcrumbs = useMemo(
    () => (navReady ? resolveBreadcrumbs(pathname) : [{ label: 'Home', href: '/' }]),
    [pathname, navReady]
  )

  useEffect(() => {
    setBreadcrumbOverride(null)
  }, [pathname])

  const setBreadcrumbItems = useCallback((items: BreadcrumbItem[]) => {
    setBreadcrumbOverride(items)
  }, [])

  const breadcrumbItems = breadcrumbOverride ?? derivedBreadcrumbs

  const value = useMemo(
    () => ({
      isCollapsed,
      setIsCollapsed,
      isMobileOpen,
      setIsMobileOpen,
      activeItem,
      breadcrumbItems,
      setBreadcrumbItems,
    }),
    [isCollapsed, isMobileOpen, activeItem, breadcrumbItems, setBreadcrumbItems]
  )

  return (
    <NavigationContext.Provider value={value}>
      {children}
    </NavigationContext.Provider>
  )
}
