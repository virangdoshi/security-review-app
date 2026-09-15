'use client'

import { ReactNode } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import {
  ArrowLeftIcon,
  ChevronRightIcon,
  HomeIcon,
} from '@heroicons/react/24/outline'
import Header from '@/components/Header'
import SidebarNavigation from '@/components/SidebarNavigation'

export type Crumb = {
  label: string
  href?: string
}

export interface PageShellProps {
  /** Breadcrumb trail. The last item renders as the active page. */
  crumbs?: Crumb[]
  /** Large page title. Rendered in the dense top row. */
  title?: ReactNode
  /** Optional one-line description under the title. */
  description?: ReactNode
  /** Actions rendered on the right of the title row (buttons, dropdowns…). */
  actions?: ReactNode
  /** Show a "Back" arrow button before the title. */
  showBack?: boolean
  /** Override the default back destination ("/"). */
  backHref?: string
  /** Constrain the main content width. Defaults to 1400px. */
  maxWidth?: number | string
  /** Turn off the top padding on the main scroll area. */
  flush?: boolean
  children: ReactNode
}

/**
 * Standard page chrome. Every authenticated screen should wrap its
 * content in this so we have one place to tune density, breadcrumbs,
 * and the title row.
 */
export default function PageShell({
  crumbs,
  title,
  description,
  actions,
  showBack,
  backHref = '/',
  maxWidth = 1400,
  flush = false,
  children,
}: PageShellProps) {
  const router = useRouter()

  return (
    <div className="flex h-screen overflow-hidden bg-bg">
      <SidebarNavigation />
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <Header />
        <main className="flex-1 overflow-y-auto">
          <div
            className={`mx-auto w-full px-4 lg:px-6 ${flush ? '' : 'py-4'} space-y-4`}
            style={{ maxWidth: typeof maxWidth === 'number' ? `${maxWidth}px` : maxWidth }}
          >
            {crumbs && crumbs.length > 0 && <Breadcrumbs items={crumbs} />}

            {(title || actions || description || showBack) && (
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3 min-w-0">
                  {showBack && (
                    <button
                      type="button"
                      onClick={() => router.push(backHref)}
                      className="btn btn-secondary !px-2 !min-h-0 h-8 flex-shrink-0"
                      aria-label="Back"
                    >
                      <ArrowLeftIcon className="w-3.5 h-3.5" />
                    </button>
                  )}
                  <div className="min-w-0">
                    {title && (
                      <h1 className="text-base font-semibold text-fg leading-tight truncate">
                        {title}
                      </h1>
                    )}
                    {description && (
                      <p className="text-xs text-fg-muted mt-0.5 truncate">{description}</p>
                    )}
                  </div>
                </div>
                {actions && (
                  <div className="flex items-center gap-2 flex-shrink-0">{actions}</div>
                )}
              </div>
            )}

            {children}
          </div>
        </main>
      </div>
    </div>
  )
}

/** Default destinations for section crumbs when a page omits `href`. */
const SECTION_HREFS: Record<string, string> = {
  Overview: '/',
  Reviews: '/reviews',
  Knowledge: '/integrations',
  System: '/settings',
  Assistant: '/managed-chat',
}

function crumbHref(item: Crumb, isLast: boolean): string | undefined {
  if (isLast) return undefined
  if (item.href) return item.href
  return SECTION_HREFS[item.label]
}

function Breadcrumbs({ items }: { items: Crumb[] }) {
  return (
    <nav className="flex items-center gap-1.5 text-xs text-fg-subtle" aria-label="Breadcrumb">
      <Link href="/" className="hover:text-fg transition-colors" aria-label="Home">
        <HomeIcon className="w-3.5 h-3.5" />
      </Link>
      {items.map((item, i) => {
        const isLast = i === items.length - 1
        const href = crumbHref(item, isLast)
        return (
          <span key={`${item.label}-${i}`} className="flex items-center gap-1.5">
            <ChevronRightIcon className="w-3 h-3" />
            {href ? (
              <Link href={href} className="hover:text-fg transition-colors">
                {item.label}
              </Link>
            ) : (
              <span className={isLast ? 'text-fg font-medium' : ''} aria-current={isLast ? 'page' : undefined}>
                {item.label}
              </span>
            )}
          </span>
        )
      })}
    </nav>
  )
}
