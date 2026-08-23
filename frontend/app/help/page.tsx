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
  MagnifyingGlassIcon,
  ChevronDownIcon,
} from '@heroicons/react/24/outline'
import PageShell from '@/components/PageShell'

interface HelpItem {
  title: string
  description: string
  action?: string
  external?: boolean
}

interface HelpCategory {
  id: string
  title: string
  description: string
  icon: React.ComponentType<{ className?: string }>
  items: HelpItem[]
}

const helpCategories: HelpCategory[] = [
  {
    id: 'getting-started',
    title: 'Getting started',
    description: 'Learn the basics',
    icon: BookOpenIcon,
    items: [
      { title: 'Quick start guide',       description: 'Up and running in 5 minutes',        action: '/docs/QUICK_START.md' },
      { title: 'First security review',   description: 'Perform your first analysis',        action: '/documents' },
      { title: 'Dashboard tour',          description: 'Key features and navigation',        action: '/' },
      { title: 'Upload documents',        description: 'Prepare documents for analysis',     action: '/documents' },
    ],
  },
  {
    id: 'features',
    title: 'Features & functionality',
    description: 'Explore the platform',
    icon: ShieldCheckIcon,
    items: [
      { title: 'Security analysis',     description: 'Threat modeling + findings',      action: '/documents' },
      { title: 'AI assistant',          description: 'In-app security chat',            action: '/managed-chat' },
      { title: 'Document search',       description: 'Search analyzed documents',       action: '/documents' },
      { title: 'Integration setup',     description: 'Confluence, Notion', action: '/integrations' },
      { title: 'Custom knowledge',      description: 'Add your own standards',          action: '/settings' },
    ],
  },
  {
    id: 'documentation',
    title: 'Documentation',
    description: 'Guides and references',
    icon: DocumentTextIcon,
    items: [
      { title: 'Usage guide',               description: 'Complete product manual',         action: '/docs/USAGE_GUIDE.md' },
      { title: 'API reference',            description: 'REST API for developers',         action: '/docs/API_REFERENCE.md' },
      { title: 'Security analysis guide',  description: 'How the analysis works',          action: '/docs/SECURITY_ANALYSIS_GUIDE.md' },
      { title: 'Integration guides',       description: 'Setup guides for integrations',   action: '/docs/KNOWLEDGE_BASE_SETUP.md' },
    ],
  },
  {
    id: 'troubleshooting',
    title: 'Troubleshooting & support',
    description: 'Common issues and contact',
    icon: ChatBubbleLeftRightIcon,
    items: [
      { title: 'FAQ',              description: 'Frequently asked questions',    action: '/docs/FAQ.md' },
      { title: 'Common issues',    description: 'Solutions to common problems',  action: '/docs/TROUBLESHOOTING.md' },
      { title: 'Contact support',  description: 'Email our support team',        action: 'mailto:support@securityreview.com' },
      { title: 'Report a bug',     description: 'File bugs and requests',        action: 'mailto:dev@securityreview.com' },
    ],
  },
]

const quickActions = [
  { title: 'New security review', description: 'Analyze a document',            action: '/documents',       icon: ShieldCheckIcon },
  { title: 'Usage guide',          description: 'Read the documentation',         action: '/docs/USAGE_GUIDE.md', icon: BookOpenIcon },
  { title: 'AI assistant',        description: 'Open the chat assistant',        action: '/managed-chat',    icon: ChatBubbleLeftRightIcon },
  { title: 'Settings',            description: 'Manage preferences',             action: '/settings',        icon: Cog6ToothIcon },
]

function openAction(action: string, external?: boolean) {
  if (external || action.startsWith('mailto:') || action.startsWith('http')) {
    window.open(action, '_blank')
  } else if (action.startsWith('/docs/')) {
    window.open(action, '_blank')
  } else {
    window.location.href = action
  }
}

export default function HelpPage() {
  const [expanded, setExpanded] = useState<string | null>('getting-started')
  const [query, setQuery] = useState('')

  const filtered = helpCategories
    .map((c) => ({
      ...c,
      items: c.items.filter(
        (i) =>
          i.title.toLowerCase().includes(query.toLowerCase()) ||
          i.description.toLowerCase().includes(query.toLowerCase())
      ),
    }))
    .filter(
      (c) =>
        c.title.toLowerCase().includes(query.toLowerCase()) ||
        c.description.toLowerCase().includes(query.toLowerCase()) ||
        c.items.length > 0
    )

  return (
    <PageShell
      crumbs={[{ label: 'System', href: '/settings' }, { label: 'Help' }]}
      title="Help & support"
      description="Find answers and learn how to get the most out of the platform."
      maxWidth={1100}
    >
      {/* Search */}
      <div className="relative max-w-md">
        <MagnifyingGlassIcon className="absolute left-2.5 top-1/2 -translate-y-1/2 w-4 h-4 text-fg-subtle" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search for help…"
          className="input !pl-9 h-9"
        />
      </div>

      {/* Quick actions */}
      <div>
        <div className="text-2xs font-semibold uppercase tracking-wider text-fg-muted mb-2">
          Quick actions
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-2.5">
          {quickActions.map((a) => {
            const Icon = a.icon
            return (
              <button
                key={a.title}
                onClick={() => openAction(a.action)}
                className="panel text-left p-3 hover:border-border-strong transition-colors"
              >
                <Icon className="w-4 h-4 text-[rgb(var(--accent))] mb-2" />
                <div className="text-sm font-medium text-fg">{a.title}</div>
                <div className="text-xs text-fg-muted mt-0.5">{a.description}</div>
              </button>
            )
          })}
        </div>
      </div>

      {/* Categories */}
      <div>
        <div className="text-2xs font-semibold uppercase tracking-wider text-fg-muted mb-2">
          Help categories
        </div>
        <div className="space-y-2">
          {filtered.map((c) => {
            const Icon = c.icon
            const isOpen = expanded === c.id
            return (
              <div key={c.id} className="panel">
                <button
                  onClick={() => setExpanded(isOpen ? null : c.id)}
                  className="w-full panel-header !normal-case !tracking-normal !font-medium !text-sm !text-fg hover:bg-panel transition-colors"
                >
                  <div className="flex items-center gap-2.5">
                    <Icon className="w-4 h-4 text-[rgb(var(--accent))]" />
                    <span>{c.title}</span>
                    <span className="text-fg-subtle font-normal text-xs">{c.description}</span>
                  </div>
                  <ChevronDownIcon
                    className={`w-3.5 h-3.5 text-fg-subtle transition-transform ${isOpen ? 'rotate-180' : ''}`}
                  />
                </button>

                {isOpen && (
                  <ul className="divide-y divide-border">
                    {c.items.map((item, i) => (
                      <li
                        key={i}
                        className="flex items-center justify-between gap-3 px-4 py-2.5 cursor-pointer hover:bg-panel-2 transition-colors"
                        onClick={() => item.action && openAction(item.action, item.external)}
                      >
                        <div className="min-w-0">
                          <div className="text-sm font-medium text-fg">{item.title}</div>
                          <div className="text-xs text-fg-muted">{item.description}</div>
                        </div>
                        {(item.external ||
                          item.action?.startsWith('mailto:') ||
                          item.action?.startsWith('http')) && (
                          <ArrowTopRightOnSquareIcon className="w-3.5 h-3.5 text-fg-subtle flex-shrink-0" />
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )
          })}
        </div>
      </div>

      {/* Still need help */}
      <div className="panel p-5">
        <div className="flex items-center gap-2 mb-2">
          <ChatBubbleLeftRightIcon className="w-4 h-4 text-[rgb(var(--accent))]" />
          <h3 className="text-sm font-semibold text-fg">Still need help?</h3>
        </div>
        <p className="text-xs text-fg-muted mb-3">
          Can&apos;t find what you&apos;re looking for? Our support team is here to help.
        </p>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => openAction('mailto:support@securityreview.com')}
            className="btn btn-primary"
          >
            <EnvelopeIcon className="w-3.5 h-3.5" />
            Email support
          </button>
          <button onClick={() => openAction('/managed-chat')} className="btn btn-secondary">
            <ChatBubbleLeftRightIcon className="w-3.5 h-3.5" />
            Open AI assistant
          </button>
        </div>
      </div>
    </PageShell>
  )
}
