'use client'

import { useCallback, useEffect, useState } from 'react'
import {
  CheckCircleIcon,
  ExclamationTriangleIcon,
} from '@heroicons/react/24/outline'
import PageShell from '@/components/PageShell'
import ApiKeysSettings from '@/components/settings/ApiKeysSettings'
import type { LlmProviderRow } from '@/components/settings/ApiKeysSettings'
import KnowledgeIntegrations from '@/components/KnowledgeIntegrations'
import type { LlmApiKeyProviderId } from '@/lib/integrationsCatalog'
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

const FALLBACK_PROVIDERS: ProvidersResponse = {
  providers: [
    { provider: 'openai',    name: 'OpenAI',           available: true,  status: 'Connected',     model: 'gpt-5.0-mini', error: undefined },
    { provider: 'anthropic', name: 'Anthropic Claude', available: false, status: 'Not configured', model: undefined,      error: 'API key not found' },
    { provider: 'gemini',    name: 'Google Gemini',    available: false, status: 'Not configured', model: undefined,      error: 'API key not found' },
  ],
  current_provider: 'openai',
  timestamp: new Date().toISOString(),
}

export default function SettingsPage() {
  const [providers, setProviders] = useState<ProvidersResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [updating, setUpdating] = useState(false)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [mounted, setMounted] = useState(false)

  useEffect(() => setMounted(true), [])

  const fetchProviders = useCallback(async () => {
    try {
      setLoading(true)
      setError(null)
      const response = await fetch('/api/settings/providers')
      let data: ProvidersResponse | null = null
      if (response.ok) {
        try {
          data = await response.json()
        } catch {
          data = null
        }
      }
      if (!data || !data.providers || data.providers.length === 0) {
        setProviders({ ...FALLBACK_PROVIDERS, timestamp: new Date().toISOString() })
      } else {
        setProviders(data)
      }
    } catch (err) {
      setError('Failed to fetch provider status')
      console.error('Error fetching providers:', err)
      setProviders({ ...FALLBACK_PROVIDERS, timestamp: new Date().toISOString() })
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
      const response = await fetch('/api/settings/provider', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ provider }),
      })
      if (!response.ok) {
        let detail = 'Failed to update provider'
        try {
          const errorData = await response.json()
          detail = errorData.detail || detail
        } catch {}
        throw new Error(detail)
      }
      const result: SettingResponse = await response.json()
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

  if (!mounted) return null

  return (
    <PageShell
      crumbs={[{ label: 'System' }, { label: 'Settings' }]}
      title="Settings"
      description="Language models, API keys, and knowledge integrations."
      showBack
      maxWidth={1100}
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
