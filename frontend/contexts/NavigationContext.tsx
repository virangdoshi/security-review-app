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

/** Sidebar highlight ids — keep aligned with SidebarNavigation item ids. */
const PATH_TO_ITEM: Record<string, string> = {
  '': 'dashboard',
  app: 'analysis',
  analysis: 'analysis',
  documents: 'analysis',
  chat: 'managed-chat',
  'managed-chat': 'managed-chat',
  upload: 'analysis',
  search: 'search',
  fetch: 'analysis',
  integrations: 'integrations',
  review: 'reviews',
  reviews: 'reviews',
  metrics: 'metrics',
  settings: 'settings',
  help: 'help',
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

/** Keep in sync with PageShell crumbs + Header titleForPath. */
function resolveBreadcrumbs(pathname: string): BreadcrumbItem[] {
  const pathSegments = pathname.split('/').filter(Boolean)
  const items: BreadcrumbItem[] = [{ label: 'Home', href: '/' }]

  if (!pathSegments.length) return items

  const root = pathSegments[0]

  if (root === 'metrics') {
    items.push({ label: 'Overview', href: '/' }, { label: 'Metrics', active: true })
    return items
  }

  if (root === 'documents') {
    if (pathSegments[1] === 'indexed') {
      items.push(
        { label: 'Reviews', href: '/reviews' },
        { label: 'Documents', active: true }
      )
    } else {
      items.push(
        { label: 'Reviews', href: '/reviews' },
        { label: 'New review', active: true }
      )
    }
    return items
  }

  if (root === 'analysis' || root === 'fetch' || root === 'upload') {
    items.push(
      { label: 'Reviews', href: '/reviews' },
      {
        label: root === 'upload' ? 'New review' : 'Analysis',
        active: true,
      }
    )
    return items
  }

  if (root === 'reviews' || root === 'review') {
    if (pathSegments[1]) {
      items.push(
        { label: 'Reviews', href: '/reviews' },
        { label: 'Review', active: true }
      )
    } else {
      items.push(
        { label: 'Reviews', href: '/reviews' },
        { label: 'History', active: true }
      )
    }
    return items
  }

  if (root === 'integrations') {
    items.push(
      { label: 'Knowledge', href: '/integrations' },
      { label: 'Integrations', active: true }
    )
    return items
  }

  if (root === 'search') {
    items.push(
      { label: 'Knowledge', href: '/integrations' },
      { label: 'Search', active: true }
    )
    return items
  }

  if (root === 'managed-chat' || root === 'chat') {
    items.push(
      { label: 'Reviews', href: '/reviews' },
      { label: 'AI assistant', active: true }
    )
    return items
  }

  if (root === 'settings') {
    items.push(
      { label: 'System', href: '/settings' },
      { label: 'Settings', active: true }
    )
    return items
  }

  if (root === 'help') {
    items.push(
      { label: 'System', href: '/settings' },
      { label: 'Help', active: true }
    )
    return items
  }

  if (root === 'app') {
    items.push(
      { label: 'Reviews', href: '/reviews' },
      { label: 'New review', active: true }
    )
    return items
  }

  items.push({
    label: root.charAt(0).toUpperCase() + root.slice(1),
    href: `/${root}`,
    active: true,
  })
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
