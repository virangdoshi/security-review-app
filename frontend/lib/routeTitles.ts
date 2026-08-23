/** Shared route → section/page labels for Header + nav breadcrumbs. */

export type RouteTitle = { section: string; page: string }

/** Keep in sync with PageShell crumbs on each route. */
export function titleForPath(pathname: string): RouteTitle {
  const parts = pathname.split('/').filter(Boolean)
  const root = parts[0] || ''

  if (!root) return { section: 'Overview', page: 'Dashboard' }

  if (root === 'metrics') return { section: 'Overview', page: 'Metrics' }

  if (root === 'documents') {
    if (parts[1] === 'indexed') return { section: 'Reviews', page: 'Documents' }
    return { section: 'Reviews', page: 'New review' }
  }

  if (root === 'analysis' || root === 'fetch') {
    return { section: 'Reviews', page: 'Analysis' }
  }

  if (root === 'upload') return { section: 'Reviews', page: 'New review' }

  if (root === 'reviews') {
    if (parts[1]) return { section: 'Reviews', page: 'Review' }
    return { section: 'Reviews', page: 'History' }
  }

  if (root === 'review') {
    return parts[1]
      ? { section: 'Reviews', page: 'Review' }
      : { section: 'Reviews', page: 'History' }
  }

  if (root === 'integrations') return { section: 'Knowledge', page: 'Integrations' }
  if (root === 'search') return { section: 'Knowledge', page: 'Search' }

  if (root === 'managed-chat' || root === 'chat') {
    return { section: 'Reviews', page: 'AI assistant' }
  }

  if (root === 'settings') return { section: 'System', page: 'Settings' }
  if (root === 'help') return { section: 'System', page: 'Help' }

  if (root === 'app') return { section: 'Reviews', page: 'New review' }

  return { section: 'Overview', page: 'Dashboard' }
}
