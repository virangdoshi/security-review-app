'use client'

import { useState, useEffect, useCallback } from 'react'
import {
  KeyIcon,
  TrashIcon,
  ExclamationTriangleIcon,
  CheckCircleIcon,
} from '@heroicons/react/24/outline'
import { apiClient } from '@/lib/apiClient'
import {
  LLM_API_KEY_PROVIDERS,
  type LlmApiKeyProviderId,
  type LlmSelectableProviderId,
} from '@/lib/integrationsCatalog'
import LocalLlmSettings from '@/components/settings/LocalLlmSettings'

type ProviderId = LlmApiKeyProviderId
type SelectableProviderId = LlmSelectableProviderId

export interface LlmProviderRow {
  provider: string
  name: string
  available: boolean
  status: string
  model?: string
  error?: string
}

interface StoredApiKey {
  id: string
  provider: string
  key_name: string
  created_at: string
  last_used?: string | null
  usage_count: number
}

interface ApiKeysSettingsProps {
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
  onKeysChanged?: () => void
  /** From GET /api/settings/providers — drives default provider dropdown */
  llmProviders?: {
    providers: LlmProviderRow[]
    current_provider: string
    timestamp?: string
  } | null
  onActiveProviderChange?: (providerId: SelectableProviderId) => void
  activeProviderUpdating?: boolean
}

export default function ApiKeysSettings({
  onKeysChanged,
  llmProviders,
  onActiveProviderChange,
  activeProviderUpdating,
}: ApiKeysSettingsProps) {
  const [keys, setKeys] = useState<StoredApiKey[]>([])
  const [loading, setLoading] = useState(true)
  const [authError, setAuthError] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [formSuccess, setFormSuccess] = useState<string | null>(null)
  const [savingProvider, setSavingProvider] = useState<ProviderId | null>(null)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [inputs, setInputs] = useState<Record<ProviderId, { key_name: string; api_key: string }>>({
    openai: { key_name: '', api_key: '' },
    anthropic: { key_name: '', api_key: '' },
    gemini: { key_name: '', api_key: '' },
  })

  const loadKeys = useCallback(async () => {
    setLoading(true)
    setAuthError(false)
    try {
      const res = await apiClient('/api/users/api-keys')
      if (res.status === 401) {
        setAuthError(true)
        setKeys([])
        return
      }
      if (!res.ok) {
        setKeys([])
        return
      }
      const data = await res.json()
      setKeys(Array.isArray(data) ? data : [])
    } catch {
      setKeys([])
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadKeys()
  }, [loadKeys])

  const keysFor = (p: ProviderId) => keys.filter((k) => k.provider === p)

  const serverRow = (id: ProviderId) => llmProviders?.providers?.find((r) => r.provider === id)

  const handleSave = async (provider: ProviderId) => {
    const { key_name, api_key } = inputs[provider]
    const name = key_name.trim()
    const secret = api_key.trim()
    if (!name || !secret) {
      setFormError('Enter a label and your API key.')
      return
    }
    setFormError(null)
    setFormSuccess(null)
    setSavingProvider(provider)
    try {
      const res = await apiClient('/api/users/api-keys', {
        method: 'POST',
        body: JSON.stringify({
          provider,
          key_name: name,
          api_key: secret,
        }),
      })
      const body = await res.json().catch(() => ({}))
      if (res.status === 401) {
        setAuthError(true)
        setFormError('Sign in required (set auth token).')
        return
      }
      if (!res.ok) {
        setFormError(typeof body.detail === 'string' ? body.detail : 'Could not save key.')
        return
      }
      setFormSuccess(
        `${LLM_API_KEY_PROVIDERS.find((x) => x.id === provider)?.label ?? provider} key saved.`
      )
      setInputs((prev) => ({
        ...prev,
        [provider]: { key_name: '', api_key: '' },
      }))
      await loadKeys()
      onKeysChanged?.()
      setTimeout(() => setFormSuccess(null), 4000)
    } catch {
      setFormError('Network error while saving key.')
    } finally {
      setSavingProvider(null)
    }
  }

  const handleDelete = async (id: string) => {
    if (!window.confirm('Remove this API key? Analysis using this provider may stop working.')) {
      return
    }
    setDeletingId(id)
    setFormError(null)
    try {
      const res = await apiClient(`/api/users/api-keys/${id}`, {
        method: 'DELETE',
      })
      if (res.status === 401) {
        setAuthError(true)
        return
      }
      if (!res.ok) {
        setFormError('Could not remove key.')
        return
      }
      await loadKeys()
      onKeysChanged?.()
    } catch {
      setFormError('Network error while removing key.')
    } finally {
      setDeletingId(null)
    }
  }

  const current = llmProviders?.current_provider ?? 'openai'

  return (
    <div className="panel">
      <div className="panel-header">
        <span className="flex items-center gap-2">
          <KeyIcon className="w-4 h-4" style={{ color: 'rgb(var(--warn))' }} />
          Language models
        </span>
      </div>

      <div className="p-4 space-y-4">
        <p className="text-xs text-fg-muted -mt-1">
          Add API keys and choose which provider runs analysis. Keys are encrypted on the server
          and never shown again.
        </p>

        {authError && (
          <div
            className="panel p-3 text-xs"
            style={{
              borderColor: 'rgb(var(--warn) / 0.4)',
              background: 'rgb(var(--warn) / 0.05)',
            }}
          >
            <div className="flex gap-2">
              <ExclamationTriangleIcon
                className="h-4 w-4 flex-shrink-0 mt-0.5"
                style={{ color: 'rgb(var(--warn))' }}
              />
              <div>
                <p className="font-medium text-fg">Authentication required</p>
                <p className="mt-1 text-fg-muted">
                  Sign in is automatic unless{' '}
                  <code className="kbd">NEXT_PUBLIC_AUTO_LOGIN=false</code>. Then call{' '}
                  <code className="kbd">POST /api/auth/login</code>, store{' '}
                  <code className="kbd">access_token</code> as{' '}
                  <code className="kbd">auth_token</code> in localStorage, and refresh.
                </p>
              </div>
            </div>
          </div>
        )}

        {formError && (
          <div
            className="panel p-3 text-xs"
            style={{
              borderColor: 'rgb(var(--bad) / 0.4)',
              background: 'rgb(var(--bad) / 0.05)',
              color: 'rgb(var(--bad))',
            }}
          >
            {formError}
          </div>
        )}

        {formSuccess && (
          <div
            className="panel p-3 text-xs flex items-center gap-2"
            style={{
              borderColor: 'rgb(var(--ok) / 0.4)',
              background: 'rgb(var(--ok) / 0.05)',
              color: 'rgb(var(--ok))',
            }}
          >
            <CheckCircleIcon className="h-4 w-4 flex-shrink-0" />
            {formSuccess}
          </div>
        )}

        {llmProviders && llmProviders.providers.length > 0 && onActiveProviderChange && (
          <div className="panel p-3 grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-start sm:gap-6 bg-panel-2">
            <div className="min-w-0">
              <p className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
                Setting
              </p>
              <label
                htmlFor="default-llm-provider"
                className="mt-0.5 block text-sm font-medium text-fg"
              >
                Default provider for analysis
              </label>
              <p className="mt-1 text-xs text-fg-muted">
                Only providers the server marks as available (saved key or server env) can be
                selected.
              </p>
            </div>
            <div className="flex flex-col gap-1.5 sm:items-end">
              <p className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle sm:text-right">
                Option
              </p>
              <div className="flex flex-wrap items-center gap-2 sm:justify-end">
                <select
                  id="default-llm-provider"
                  className="input w-auto min-w-[12rem] max-w-md"
                  value={current}
                  disabled={!!activeProviderUpdating || authError}
                  onChange={(e) =>
                    onActiveProviderChange(e.target.value as SelectableProviderId)
                  }
                >
                  {llmProviders.providers.map((row) => (
                    <option key={row.provider} value={row.provider} disabled={!row.available}>
                      {row.name}
                      {!row.available ? ' — not available' : ''}
                    </option>
                  ))}
                </select>
                {activeProviderUpdating ? (
                  <span className="text-2xs text-fg-subtle">Updating…</span>
                ) : null}
              </div>
            </div>
          </div>
        )}

        <LocalLlmSettings
          disabled={authError}
          onConfigChanged={() => {
            onKeysChanged?.()
          }}
        />

        {loading ? (
          <p className="text-xs text-fg-muted">Loading keys…</p>
        ) : (
          <div className="space-y-3">
            {LLM_API_KEY_PROVIDERS.map((p) => {
              const row = serverRow(p.id)
              const hasKeys = keysFor(p.id).length > 0
              return (
                <div
                  key={p.id}
                  className="panel p-3 grid gap-3 sm:grid-cols-[minmax(0,13rem)_1fr] sm:gap-6"
                >
                  <div className="min-w-0 border-b border-border pb-3 sm:border-b-0 sm:border-r sm:pb-0 sm:pr-6">
                    <p className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
                      Provider
                    </p>
                    <h3 className="mt-0.5 text-sm font-medium text-fg">{p.label}</h3>
                    <dl className="mt-2 space-y-1.5 text-xs">
                      <div className="grid grid-cols-[4.5rem_1fr] gap-x-2 gap-y-1">
                        <dt className="text-fg-subtle">Status</dt>
                        <dd className="flex flex-wrap gap-1">
                          <span
                            className={`badge ${row?.available ? 'badge-ok' : 'badge-neutral'}`}
                          >
                            {row?.available ? 'Available' : 'Not available'}
                          </span>
                          {hasKeys ? (
                            <span className="badge badge-accent">
                              {keysFor(p.id).length} key
                              {keysFor(p.id).length === 1 ? '' : 's'}
                            </span>
                          ) : null}
                        </dd>
                      </div>
                      {row?.model ? (
                        <div className="grid grid-cols-[4.5rem_1fr] gap-x-2">
                          <dt className="text-fg-subtle">Model</dt>
                          <dd className="font-medium text-fg">{row.model}</dd>
                        </div>
                      ) : null}
                    </dl>
                    {row?.error && !row.available ? (
                      <p className="mt-1.5 text-2xs" style={{ color: 'rgb(var(--bad))' }}>
                        {row.error}
                      </p>
                    ) : null}
                  </div>

                  <div className="min-w-0">
                    <p className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
                      Keys
                    </p>
                    <p className="mt-0.5 text-xs text-fg-muted">
                      Add or remove API keys for this provider.
                    </p>

                    {hasKeys && (
                      <ul className="mt-2 space-y-1.5">
                        {keysFor(p.id).map((k) => (
                          <li
                            key={k.id}
                            className="panel grid gap-2 px-3 py-2 text-xs sm:grid-cols-[1fr_auto] sm:items-center"
                          >
                            <div>
                              <span className="font-medium text-fg">{k.key_name}</span>
                              <span className="ml-2 text-fg-subtle">
                                {new Date(k.created_at).toLocaleString(undefined, {
                                  dateStyle: 'medium',
                                  timeStyle: 'short',
                                })}
                              </span>
                            </div>
                            <button
                              type="button"
                              onClick={() => handleDelete(k.id)}
                              disabled={deletingId === k.id}
                              className="btn btn-outline h-7 px-2 text-2xs justify-self-start sm:justify-self-end disabled:opacity-50"
                              style={{ color: 'rgb(var(--bad))' }}
                            >
                              <TrashIcon className="h-3 w-3" />
                              {deletingId === k.id ? 'Removing…' : 'Remove'}
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}

                    <div className="mt-3 grid gap-2 sm:grid-cols-2">
                      <div>
                        <label className="mb-1 block text-2xs font-medium uppercase tracking-wider text-fg-subtle">
                          Key label
                        </label>
                        <input
                          type="text"
                          autoComplete="off"
                          value={inputs[p.id].key_name}
                          onChange={(e) =>
                            setInputs((prev) => ({
                              ...prev,
                              [p.id]: { ...prev[p.id], key_name: e.target.value },
                            }))
                          }
                          placeholder="e.g. Work laptop"
                          className="input"
                        />
                      </div>
                      <div className="sm:col-span-2">
                        <label className="mb-1 block text-2xs font-medium uppercase tracking-wider text-fg-subtle">
                          API key
                        </label>
                        <input
                          type="password"
                          autoComplete="off"
                          value={inputs[p.id].api_key}
                          onChange={(e) =>
                            setInputs((prev) => ({
                              ...prev,
                              [p.id]: { ...prev[p.id], api_key: e.target.value },
                            }))
                          }
                          placeholder={p.placeholder}
                          className="input font-mono"
                        />
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleSave(p.id)}
                      disabled={!!savingProvider || authError}
                      className="btn btn-primary mt-3 disabled:opacity-50"
                    >
                      {savingProvider === p.id ? 'Saving…' : 'Save key'}
                    </button>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
