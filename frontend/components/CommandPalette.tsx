'use client'

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  MagnifyingGlassIcon,
  DocumentTextIcon,
  ChatBubbleLeftRightIcon,
  Cog6ToothIcon,
  ChartBarIcon,
  ClockIcon,
  ShieldCheckIcon,
  ArrowUpTrayIcon,
  LinkIcon,
  Squares2X2Icon,
  SunIcon,
  MoonIcon,
} from '@heroicons/react/24/outline'
import { useDarkMode } from '@/contexts/DarkModeContext'

type Command = {
  id: string
  title: string
  hint?: string
  icon: React.ElementType
  group: 'Navigate' | 'Actions' | 'System'
  shortcut?: string
  run: () => void
}

/**
 * Global command palette. Listens for ⌘K / Ctrl+K anywhere in the app and
 * can also be opened programmatically by dispatching the same keyboard
 * event (the Header's search button does this).
 *
 * Mounted once, at the root, via RootLayout.
 */
export default function CommandPalette() {
  const router = useRouter()
  const { darkMode, toggleDarkMode } = useDarkMode()

  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [index, setIndex] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)

  // Global open shortcut + programmatic opener.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const isK = e.key === 'k' || e.key === 'K'
      if (isK && (e.metaKey || e.ctrlKey)) {
        e.preventDefault()
        setOpen((o) => !o)
      }
    }
    const onOpen = () => setOpen(true)
    window.addEventListener('keydown', onKey)
    window.addEventListener('command-palette:open', onOpen as EventListener)
    return () => {
      window.removeEventListener('keydown', onKey)
      window.removeEventListener('command-palette:open', onOpen as EventListener)
    }
  }, [])

  // Focus the input on open.
  useEffect(() => {
    if (open) {
      setQuery('')
      setIndex(0)
      requestAnimationFrame(() => inputRef.current?.focus())
    }
  }, [open])

  const go = useCallback((href: string) => {
    router.push(href)
    setOpen(false)
  }, [router])

  const commands: Command[] = useMemo(
    () => [
      { id: 'nav-dashboard',    title: 'Go to Dashboard',     icon: Squares2X2Icon,          group: 'Navigate', shortcut: 'G D', run: () => go('/') },
      { id: 'nav-new-review',   title: 'Start new review',    icon: ShieldCheckIcon,         group: 'Navigate', shortcut: 'G N', run: () => go('/documents') },
      { id: 'nav-documents',    title: 'Browse documents',    icon: DocumentTextIcon,        group: 'Navigate', shortcut: 'G C', run: () => go('/documents/indexed') },
      { id: 'nav-upload',       title: 'Upload document',     icon: ArrowUpTrayIcon,         group: 'Navigate', shortcut: 'G U', run: () => go('/documents?mode=upload') },
      { id: 'nav-history',      title: 'Review history',      icon: ClockIcon,               group: 'Navigate', shortcut: 'G H', run: () => go('/reviews') },
      { id: 'nav-integrations', title: 'Integrations',        icon: LinkIcon,                group: 'Navigate', shortcut: 'G I', run: () => go('/integrations') },
      { id: 'nav-metrics',      title: 'Metrics',             icon: ChartBarIcon,            group: 'Navigate', shortcut: 'G M', run: () => go('/metrics') },
      { id: 'nav-chat',         title: 'Open AI assistant',   icon: ChatBubbleLeftRightIcon, group: 'Navigate', shortcut: 'G A', run: () => go('/managed-chat') },
      { id: 'nav-settings',     title: 'Settings',            icon: Cog6ToothIcon,           group: 'Navigate', shortcut: 'G S', run: () => go('/settings') },

      {
        id: 'sys-toggle-theme',
        title: darkMode ? 'Switch to light mode' : 'Switch to dark mode',
        hint: 'Theme',
        icon: darkMode ? SunIcon : MoonIcon,
        group: 'System',
        run: () => {
          toggleDarkMode()
          setOpen(false)
        },
      },
    ],
    [darkMode, toggleDarkMode, go]
  )

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return commands
    return commands.filter(
      (c) =>
        c.title.toLowerCase().includes(q) ||
        (c.hint && c.hint.toLowerCase().includes(q))
    )
  }, [query, commands])

  // Reset index when query changes.
  useEffect(() => setIndex(0), [query])

  // Keyboard nav within the palette.
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false)
      } else if (e.key === 'ArrowDown') {
        e.preventDefault()
        setIndex((i) => Math.min(i + 1, Math.max(filtered.length - 1, 0)))
      } else if (e.key === 'ArrowUp') {
        e.preventDefault()
        setIndex((i) => Math.max(i - 1, 0))
      } else if (e.key === 'Enter') {
        e.preventDefault()
        filtered[index]?.run()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, filtered, index])

  if (!open) return null

  // Group commands for display while preserving the filtered order.
  const groups: Array<{ label: Command['group']; items: Command[] }> = []
  for (const cmd of filtered) {
    const existing = groups.find((g) => g.label === cmd.group)
    if (existing) existing.items.push(cmd)
    else groups.push({ label: cmd.group, items: [cmd] })
  }

  // Compute flat index → grouped item for "selected" highlight.
  const flatIndex = (g: number, i: number) => {
    let count = 0
    for (let k = 0; k < g; k++) count += groups[k].items.length
    return count + i
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center pt-20 animate-in"
      role="dialog"
      aria-modal="true"
      aria-label="Command palette"
    >
      <div className="absolute inset-0 bg-black/50" onClick={() => setOpen(false)} />

      <div className="relative w-full max-w-xl mx-4 panel shadow-pop animate-up">
        {/* Search row */}
        <div className="flex items-center gap-2 px-3 h-11 border-b border-border">
          <MagnifyingGlassIcon className="w-4 h-4 text-fg-subtle flex-shrink-0" />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Type a command or search…"
            className="flex-1 bg-transparent outline-none text-sm text-fg placeholder:text-fg-subtle"
          />
          <kbd className="kbd">ESC</kbd>
        </div>

        {/* Results */}
        <div className="max-h-80 overflow-y-auto py-1">
          {filtered.length === 0 ? (
            <div className="px-4 py-8 text-center text-sm text-fg-muted">
              No results for <span className="font-medium text-fg">{`"${query}"`}</span>
            </div>
          ) : (
            groups.map((group, gi) => (
              <div key={group.label} className="py-1">
                <div className="px-3 pt-1 pb-1 text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
                  {group.label}
                </div>
                {group.items.map((cmd, ci) => {
                  const Icon = cmd.icon
                  const fi = flatIndex(gi, ci)
                  const selected = fi === index
                  return (
                    <button
                      key={cmd.id}
                      onClick={cmd.run}
                      onMouseEnter={() => setIndex(fi)}
                      className={`w-full flex items-center gap-3 px-3 py-2 text-sm text-left transition-colors ${
                        selected
                          ? 'bg-[rgb(var(--accent)/0.12)] text-[rgb(var(--accent))]'
                          : 'text-fg hover:bg-panel-2'
                      }`}
                    >
                      <Icon className="w-4 h-4 flex-shrink-0 opacity-80" />
                      <span className="flex-1 truncate">{cmd.title}</span>
                      {cmd.shortcut && (
                        <span className="flex items-center gap-1">
                          {cmd.shortcut.split(' ').map((k, i) => (
                            <kbd key={i} className="kbd">{k}</kbd>
                          ))}
                        </span>
                      )}
                    </button>
                  )
                })}
              </div>
            ))
          )}
        </div>

        {/* Footer hints */}
        <div className="flex items-center justify-between gap-3 px-3 h-8 text-2xs text-fg-subtle border-t border-border bg-panel-2">
          <div className="flex items-center gap-1">
            <kbd className="kbd">↑</kbd>
            <kbd className="kbd">↓</kbd>
            <span>navigate</span>
          </div>
          <div className="flex items-center gap-1">
            <kbd className="kbd">↵</kbd>
            <span>select</span>
          </div>
          <div className="flex items-center gap-1">
            <kbd className="kbd">⌘</kbd>
            <kbd className="kbd">K</kbd>
            <span>toggle</span>
          </div>
        </div>
      </div>
    </div>
  )
}
