'use client'

import { useCallback, useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  CheckCircleIcon,
  ExclamationTriangleIcon,
} from '@heroicons/react/24/outline'
import PageShell from '@/components/PageShell'
import ApiKeysSettings from '@/components/settings/ApiKeysSettings'
import type { LlmProviderRow } from '@/components/settings/ApiKeysSettings'
import AdminUsersSettings from '@/components/settings/AdminUsersSettings'
import KnowledgeIntegrations from '@/components/KnowledgeIntegrations'
import type { LlmApiKeyProviderId } from '@/lib/integrationsCatalog'
import { apiClient, apiJson } from '@/lib/apiClient'
import { fetchCurrentUser, logoutSession, type SessionUser } from '@/lib/sessionAuth'
import { formatToLocalDateTime } from '../../lib/dateUtils'

interface ProvidersResponse {
  providers: LlmProviderRow[]
  current_provider: string
  timestamp: string
}

interface SettingResponse {
  provider: string
  status: string
  timestamp: string
}

export default function SettingsPage() {
  const router = useRouter()
  const [providers, setProviders] = useState<ProvidersResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [updating, setUpdating] = useState(false)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [mounted, setMounted] = useState(false)
  const [sessionUser, setSessionUser] = useState<SessionUser | null>(null)

  useEffect(() => setMounted(true), [])

  useEffect(() => {
    void fetchCurrentUser().then(setSessionUser)
  }, [])

  const fetchProviders = useCallback(async () => {
    try {
      setLoading(true)
      setError(null)
      const response = await apiClient('/api/settings/providers', { skipAuthRedirect: false })
      if (!response.ok) {
        setProviders(null)
        setError(`Failed to fetch providers (${response.status})`)
        return
      }
      let data: ProvidersResponse | null = null
      try {
        data = await response.json()
      } catch {
        data = null
      }
      if (!data || !data.providers || data.providers.length === 0) {
        setProviders(null)
        setError('No LLM providers returned from the server')
      } else {
        setProviders(data)
      }
    } catch (err) {
      setError('Failed to fetch provider status')
      console.error('Error fetching providers:', err)
      setProviders(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void fetchProviders()
  }, [fetchProviders])

  const handleProviderChange = async (provider: LlmApiKeyProviderId) => {
    if (!providers?.providers.find((p) => p.provider === provider && p.available)) return
    try {
      setUpdating(true)
      setSuccessMessage(null)
      const result = await apiJson<SettingResponse>('/api/settings/provider', {
        method: 'POST',
        body: JSON.stringify({ provider }),
      })
      setSuccessMessage(`Default provider set to ${result.provider}`)
      await fetchProviders()
      setTimeout(() => setSuccessMessage(null), 3000)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update provider')
      console.error('Error updating provider:', err)
    } finally {
      setUpdating(false)
    }
  }

  const handleLogout = async () => {
    await logoutSession()
    router.replace('/login')
  }

  if (!mounted) return null

  return (
    <PageShell
      crumbs={[{ label: 'System' }, { label: 'Settings' }]}
      title="Settings"
      description="Language models, API keys, and knowledge integrations."
      showBack
      maxWidth={1100}
      actions={
        <div className="flex items-center gap-3 text-sm">
          {sessionUser && (
            <span className="text-fg-muted truncate max-w-[200px]">{sessionUser.email}</span>
          )}
          <button type="button" className="btn btn-secondary" onClick={() => void handleLogout()}>
            Sign out
          </button>
        </div>
      }
    >
      {loading ? (
        <div className="panel p-6">
          <div className="flex items-center gap-3 text-fg-muted text-sm">
            <div className="w-3 h-3 rounded-full border-2 border-border border-t-accent animate-spin" />
            Loading settings…
          </div>
        </div>
      ) : (
        <>
          {successMessage && (
            <Banner tone="ok" icon={<CheckCircleIcon className="w-4 h-4" />}>
              {successMessage}
            </Banner>
          )}
          {error && (
            <Banner tone="bad" icon={<ExclamationTriangleIcon className="w-4 h-4" />}>
              {error}
            </Banner>
          )}

          <section aria-labelledby="settings-models-heading">
            <h2 id="settings-models-heading" className="sr-only">
              Language models and API keys
            </h2>
            <ApiKeysSettings
              onKeysChanged={() => void fetchProviders()}
              llmProviders={providers}
              onActiveProviderChange={(id) => void handleProviderChange(id)}
              activeProviderUpdating={updating}
            />
          </section>

          <section aria-labelledby="settings-knowledge-heading">
            <h2 id="settings-knowledge-heading" className="sr-only">
              Knowledge integrations
            </h2>
            <KnowledgeIntegrations layout="settings" />
          </section>

          {sessionUser?.is_superuser && (
            <section aria-labelledby="settings-users-heading">
              <h2 id="settings-users-heading" className="sr-only">
                User management
              </h2>
              <AdminUsersSettings />
            </section>
          )}

          {providers?.timestamp && (
            <p className="text-center text-2xs text-fg-subtle pt-2">
              Provider status updated {formatToLocalDateTime(providers.timestamp)}
            </p>
          )}
        </>
      )}
    </PageShell>
  )
}

function Banner({
  tone,
  icon,
  children,
}: {
  tone: 'ok' | 'bad'
  icon: React.ReactNode
  children: React.ReactNode
}) {
  const toneClass = tone === 'ok' ? 'badge-ok' : 'badge-bad'
  return (
    <div
      className="panel flex items-start gap-2 px-3 py-2.5 text-sm"
      style={{
        borderColor:
          tone === 'ok' ? 'rgb(var(--ok) / 0.35)' : 'rgb(var(--bad) / 0.35)',
      }}
    >
      <span className={`badge ${toneClass} mt-0.5`}>{icon}</span>
      <p className="text-fg">{children}</p>
    </div>
  )
}
