'use client'

import { useEffect, useState } from 'react'
import {
  MagnifyingGlassIcon,
  BellIcon,
  MoonIcon,
  SunIcon,
  BoltIcon,
} from '@heroicons/react/24/outline'
import { useDarkMode } from '@/contexts/DarkModeContext'
import { useNavigation } from '@/contexts/NavigationContext'

export default function Header() {
  const { darkMode, toggleDarkMode } = useDarkMode()
  const { activeItem } = useNavigation()
  const [now, setNow] = useState<string>('')

  // Live clock — a small bit of "system running" signal that dashboards use.
  useEffect(() => {
    const tick = () => {
      const d = new Date()
      setNow(
        d.toLocaleTimeString([], {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        })
      )
    }
    tick()
    const id = setInterval(tick, 1000)
    return () => clearInterval(id)
  }, [])

  const pageTitle = titleFor(activeItem)

  return (
    <header className="flex items-center h-12 border-b border-border bg-panel/80 backdrop-blur-sm px-4 gap-4">
      {/* Context label */}
      <div className="flex items-center gap-2 min-w-0" suppressHydrationWarning>
        <span
          className="text-xs font-semibold uppercase tracking-wider text-fg-subtle"
          suppressHydrationWarning
        >
          {pageTitle.section}
        </span>
        <span className="text-fg-subtle">/</span>
        <span className="text-sm font-medium text-fg truncate" suppressHydrationWarning>
          {pageTitle.page}
        </span>
      </div>

      {/* Global search */}
      <div className="flex-1 flex justify-center">
        <button
          type="button"
          className="group flex items-center gap-2 w-full max-w-md h-8 px-2.5 rounded-md border border-border bg-panel-2 text-fg-subtle text-sm hover:border-border-strong hover:text-fg transition-colors"
          onClick={() => {
            window.dispatchEvent(new CustomEvent('command-palette:open'))
          }}
        >
          <MagnifyingGlassIcon className="w-4 h-4 flex-shrink-0" />
          <span className="flex-1 text-left">Search documents, findings, integrations…</span>
          <span className="flex items-center gap-1">
            <kbd className="kbd">⌘</kbd>
            <kbd className="kbd">K</kbd>
          </span>
        </button>
      </div>

      {/* Right cluster */}
      <div className="flex items-center gap-1.5">
        <StatusPill />

        <span className="hidden md:inline-flex items-center gap-1.5 px-2 h-7 rounded-md border border-border bg-panel-2 text-2xs font-mono text-fg-muted tabular">
          {now}
        </span>

        <button
          type="button"
          aria-label="Notifications"
          className="btn btn-ghost !px-1.5 !min-h-0 h-7 w-7 relative"
        >
          <BellIcon className="w-4 h-4" />
          <span className="absolute top-1 right-1 w-1.5 h-1.5 rounded-full bg-[rgb(var(--bad))]" />
        </button>

        <button
          type="button"
          onClick={() => toggleDarkMode()}
          aria-label="Toggle dark mode"
          className="btn btn-ghost !px-1.5 !min-h-0 h-7 w-7"
        >
          {darkMode ? <SunIcon className="w-4 h-4" /> : <MoonIcon className="w-4 h-4" />}
        </button>

        <div className="ml-1 h-6 w-px bg-border" />

        <div
          className="h-7 w-7 rounded-md flex items-center justify-center text-2xs font-semibold"
          style={{
            background: 'rgb(var(--accent) / 0.15)',
            color: 'rgb(var(--accent))',
          }}
          title="You"
        >
          YA
        </div>
      </div>
    </header>
  )
}

function StatusPill() {
  return (
    <span className="hidden sm:inline-flex items-center gap-1.5 px-2 h-7 rounded-md border border-border bg-panel-2 text-2xs font-medium text-fg-muted">
      <BoltIcon className="w-3.5 h-3.5 text-[rgb(var(--ok))]" />
      <span>All systems</span>
      <span className="sev-dot sev-dot-ok" />
    </span>
  )
}

function titleFor(activeItem: string | undefined): { section: string; page: string } {
  switch (activeItem) {
    case 'dashboard':
      return { section: 'Overview', page: 'Dashboard' }
    case 'analysis':
      return { section: 'Reviews', page: 'New review' }
    case 'documents-list':
      return { section: 'Reviews', page: 'Documents' }
    case 'upload':
      return { section: 'Reviews', page: 'Upload' }
    case 'search':
      return { section: 'Knowledge', page: 'Search' }
    case 'integrations':
      return { section: 'Knowledge', page: 'Integrations' }
    case 'managed-chat':
      return { section: 'Reviews', page: 'AI assistant' }
    case 'reviews':
      return { section: 'Reviews', page: 'History' }
    case 'metrics':
      return { section: 'Overview', page: 'Metrics' }
    case 'settings':
      return { section: 'System', page: 'Settings' }
    case 'help':
      return { section: 'System', page: 'Help' }
    default:
      return { section: 'Overview', page: 'Dashboard' }
  }
}
