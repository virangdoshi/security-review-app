'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  ShieldCheckIcon,
  DocumentTextIcon,
  ChartBarIcon,
  ArrowUpTrayIcon,
  MagnifyingGlassIcon,
  LinkIcon,
  Cog6ToothIcon,
  EyeIcon,
  Bars3Icon,
  XMarkIcon,
  QuestionMarkCircleIcon,
  ChevronDoubleLeftIcon,
  ChevronDoubleRightIcon,
  Squares2X2Icon,
} from '@heroicons/react/24/outline'
import { useNavigation } from '@/contexts/NavigationContext'

type NavItem = {
  id: string
  label: string
  href: string
  icon: React.ComponentType<{ className?: string }>
  badge?: string | number
  dotClass?: string
}

type NavSection = {
  id: string
  label: string
  items: NavItem[]
}

const navSections: NavSection[] = [
  {
    id: 'overview',
    label: 'Overview',
    items: [
      { id: 'dashboard', label: 'Dashboard', href: '/', icon: Squares2X2Icon },
      { id: 'metrics', label: 'Metrics', href: '/metrics', icon: ChartBarIcon },
    ],
  },
  {
    id: 'reviews',
    label: 'Reviews',
    items: [
      { id: 'analysis', label: 'New review', href: '/documents', icon: ShieldCheckIcon },
      { id: 'documents-list', label: 'Documents', href: '/documents/indexed', icon: DocumentTextIcon },
      { id: 'upload', label: 'Upload', href: '/upload', icon: ArrowUpTrayIcon },
      { id: 'reviews', label: 'History', href: '/reviews', icon: EyeIcon },
    ],
  },
  {
    id: 'knowledge',
    label: 'Knowledge',
    items: [
      { id: 'search', label: 'Search', href: '/search', icon: MagnifyingGlassIcon },
      { id: 'integrations', label: 'Integrations', href: '/integrations', icon: LinkIcon, dotClass: 'sev-dot-ok' },
    ],
  },
  {
    id: 'system',
    label: 'System',
    items: [
      { id: 'settings', label: 'Settings', href: '/settings', icon: Cog6ToothIcon },
      { id: 'help', label: 'Help', href: '/help', icon: QuestionMarkCircleIcon },
    ],
  },
]

interface SidebarNavigationProps {
  className?: string
}

export default function SidebarNavigation({ className = '' }: SidebarNavigationProps) {
  const router = useRouter()
  const { isCollapsed, setIsCollapsed, isMobileOpen, setIsMobileOpen, activeItem } = useNavigation()
  const [mounted, setMounted] = useState(false)

  useEffect(() => setMounted(true), [])

  const handleNavigation = (href: string) => {
    router.push(href)
    setIsMobileOpen(false)
  }

  const Row = ({ item }: { item: NavItem }) => {
    // Wait until navReady (via empty activeItem pre-mount) to avoid SSR/client mismatch.
    const isActive = mounted && activeItem === item.id
    const Icon = item.icon
    return (
      <button
        onClick={() => handleNavigation(item.href)}
        className={`nav-item ${isActive ? 'is-active' : ''} ${isCollapsed ? 'justify-center !px-0' : ''}`}
        title={isCollapsed ? item.label : undefined}
        suppressHydrationWarning
      >
        <Icon className="w-[18px] h-[18px] flex-shrink-0" />
        {!isCollapsed && (
          <>
            <span className="flex-1 text-left truncate">{item.label}</span>
            {item.dotClass && <span className={`sev-dot ${item.dotClass}`} />}
            {item.badge != null && (
              <span className="badge badge-neutral !py-0">{item.badge}</span>
            )}
          </>
        )}
      </button>
    )
  }

  const shell = (
    <div className={`flex flex-col h-full bg-panel border-r border-border ${className}`}>
      {/* Brand */}
      <div className={`flex items-center ${isCollapsed ? 'justify-center' : 'justify-between'} h-12 px-3 border-b border-border`}>
        <div className={`flex items-center gap-2 min-w-0 ${isCollapsed ? 'justify-center' : ''}`}>
          <div
            className="h-6 w-6 flex items-center justify-center rounded"
            style={{ background: 'rgb(var(--accent) / 0.15)', color: 'rgb(var(--accent))' }}
          >
            <ShieldCheckIcon className="w-4 h-4" />
          </div>
          {!isCollapsed && (
            <div className="flex flex-col min-w-0">
              <span className="text-sm font-semibold text-fg truncate leading-tight">SecReview</span>
              <span className="text-2xs text-fg-subtle leading-tight">AI Assistant</span>
            </div>
          )}
        </div>

        {!isCollapsed && (
          <button
            onClick={() => setIsCollapsed(true)}
            className="hidden lg:flex btn btn-ghost !p-1 h-6 w-6 !min-h-0"
            aria-label="Collapse sidebar"
          >
            <ChevronDoubleLeftIcon className="w-3.5 h-3.5" />
          </button>
        )}

        <button
          onClick={() => setIsMobileOpen(false)}
          className="lg:hidden btn btn-ghost !p-1 h-6 w-6 !min-h-0"
          aria-label="Close menu"
        >
          <XMarkIcon className="w-4 h-4" />
        </button>
      </div>

      {/* Navigation */}
      <nav className={`flex-1 overflow-y-auto ${isCollapsed ? 'px-2 py-3' : 'px-3 py-3'}`}>
        {navSections.map((section) => (
          <div key={section.id} className="mb-1">
            {!isCollapsed && <div className="nav-section-label">{section.label}</div>}
            <div className="space-y-0.5 mt-1">
              {section.items.map((item) => (
                <Row key={item.id} item={item} />
              ))}
            </div>
          </div>
        ))}
      </nav>

      {/* Footer: collapse toggle (when collapsed) + tiny status */}
      <div className={`border-t border-border ${isCollapsed ? 'p-2' : 'p-3'}`}>
        {isCollapsed ? (
          <button
            onClick={() => setIsCollapsed(false)}
            className="btn btn-ghost w-full !px-0 h-7"
            aria-label="Expand sidebar"
          >
            <ChevronDoubleRightIcon className="w-3.5 h-3.5" />
          </button>
        ) : (
          <div className="flex items-center justify-between text-2xs text-fg-subtle">
            <span className="inline-flex items-center gap-1.5">
              <span className="sev-dot sev-dot-ok" />
              Backend online
            </span>
            <span className="font-mono">v1.0</span>
          </div>
        )}
      </div>
    </div>
  )

  return (
    <>
      {isMobileOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-40 lg:hidden"
          onClick={() => setIsMobileOpen(false)}
        />
      )}

      {/* Mobile */}
      <div
        className={`fixed inset-y-0 left-0 z-50 w-60 transform transition-transform duration-200 ease-out lg:hidden ${
          isMobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {shell}
      </div>

      {/* Desktop */}
      <div
        className={`hidden lg:flex lg:flex-shrink-0 transition-[width] duration-200 ${
          isCollapsed ? 'lg:w-14' : 'lg:w-56'
        }`}
      >
        {shell}
      </div>

      {/* Mobile FAB */}
      <button
        onClick={() => setIsMobileOpen(true)}
        className="lg:hidden fixed bottom-4 right-4 h-10 w-10 rounded-md shadow-pop z-30 flex items-center justify-center"
        style={{ background: 'rgb(var(--accent-hi))', color: '#fff' }}
        aria-label="Open menu"
      >
        <Bars3Icon className="w-5 h-5" />
      </button>
    </>
  )
}
