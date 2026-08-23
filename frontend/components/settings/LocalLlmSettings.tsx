'use client'

import { useCallback, useEffect, useState } from 'react'
import { apiClient } from '@/lib/apiClient'

interface LocalLlmConfig {
  base_url: string
  model: string
  api_key_set: boolean
  configured: boolean
}

interface LocalModel {
  id: string
  name: string
}

interface LocalLlmSettingsProps {
  onConfigChanged?: () => void
  disabled?: boolean
}

export default function LocalLlmSettings({ onConfigChanged, disabled }: LocalLlmSettingsProps) {
  const [baseUrl, setBaseUrl] = useState('http://127.0.0.1:11434/v1')
  const [model, setModel] = useState('')
  const [apiKey, setApiKey] = useState('')
  const [models, setModels] = useState<LocalModel[]>([])
  const [listError, setListError] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const [formSuccess, setFormSuccess] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [saving, setSaving] = useState(false)

  const loadConfig = useCallback(async () => {
    setLoading(true)
    try {
      const res = await apiClient('/api/settings/local-llm')
      if (!res.ok) {
        return
      }
      const data = (await res.json()) as LocalLlmConfig
      if (data.base_url) setBaseUrl(data.base_url)
      if (data.model) setModel(data.model)
    } catch {
      /* ignore */
    } finally {
      setLoading(false)
    }
  }, [])

  const refreshModels = useCallback(async (url?: string) => {
    setRefreshing(true)
    setListError(null)
    try {
      const q = encodeURIComponent((url ?? baseUrl).trim())
      const res = await apiClient(`/api/settings/local-llm/models?base_url=${q}`)
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        setModels([])
        setListError(
          typeof data.detail === 'string' ? data.detail : 'Failed to list models'
        )
        return
      }
      const list = Array.isArray(data.models) ? (data.models as LocalModel[]) : []
      setModels(list)
      if (data.error) setListError(String(data.error))
      if (list.length && model && !list.some((m) => m.id === model)) {
        setModel('')
      }
      if (list.length && !model) {
        setModel(list[0].id)
      }
    } catch {
      setModels([])
      setListError('Could not reach local LLM to list models')
    } finally {
      setRefreshing(false)
    }
  }, [baseUrl, model])

  useEffect(() => {
    void loadConfig()
  }, [loadConfig])

  useEffect(() => {
    if (!loading && baseUrl.trim()) {
      void refreshModels(baseUrl)
    }
    // Only on initial load after config
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loading])

  const handleSave = async () => {
    setFormError(null)
    setFormSuccess(null)
    if (!baseUrl.trim()) {
      setFormError('Base URL is required')
      return
    }
    if (!model.trim()) {
      setFormError('Select a model from the list (refresh if empty)')
      return
    }
    setSaving(true)
    try {
      const body: Record<string, string> = {
        base_url: baseUrl.trim(),
        model: model.trim(),
      }
      if (apiKey.trim()) body.api_key = apiKey.trim()
      const res = await apiClient('/api/settings/local-llm', {
        method: 'PUT',
        body: JSON.stringify(body),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        setFormError(
          typeof data.detail === 'string' ? data.detail : 'Failed to save local LLM settings'
        )
        return
      }
      setFormSuccess('Local LLM settings saved')
      setApiKey('')
      onConfigChanged?.()
      setTimeout(() => setFormSuccess(null), 3000)
    } catch {
      setFormError('Failed to save local LLM settings')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="panel p-3 grid gap-3 sm:grid-cols-[minmax(0,13rem)_1fr] sm:gap-6">
      <div className="min-w-0 border-b border-border pb-3 sm:border-b-0 sm:border-r sm:pb-0 sm:pr-6">
        <p className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
          Provider
        </p>
        <h3 className="mt-0.5 text-sm font-medium text-fg">Local (Ollama)</h3>
        <p className="mt-2 text-xs text-fg-muted">
          OpenAI-compatible endpoint (Ollama default{' '}
          <code className="text-2xs">http://127.0.0.1:11434/v1</code>). Models are listed from
          your local server.
        </p>
      </div>

      <div className="min-w-0 space-y-3">
        {loading ? (
          <p className="text-xs text-fg-muted">Loading local LLM settings…</p>
        ) : (
          <>
            <div>
              <label className="mb-1 block text-2xs font-medium uppercase tracking-wider text-fg-subtle">
                Base URL
              </label>
              <input
                type="url"
                className="input font-mono text-xs"
                value={baseUrl}
                disabled={disabled}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder="http://127.0.0.1:11434/v1"
              />
            </div>

            <div className="flex flex-wrap items-end gap-2">
              <div className="min-w-[12rem] flex-1">
                <label className="mb-1 block text-2xs font-medium uppercase tracking-wider text-fg-subtle">
                  Model
                </label>
                <select
                  className="input"
                  value={model}
                  disabled={disabled || models.length === 0}
                  onChange={(e) => setModel(e.target.value)}
                >
                  {models.length === 0 ? (
                    <option value="">No models — refresh after starting Ollama</option>
                  ) : (
                    <>
                      <option value="">Select a model…</option>
                      {models.map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.name}
                        </option>
                      ))}
                    </>
                  )}
                </select>
              </div>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={disabled || refreshing || !baseUrl.trim()}
                onClick={() => void refreshModels()}
              >
                {refreshing ? 'Refreshing…' : 'Refresh models'}
              </button>
            </div>

            {listError ? (
              <p className="text-2xs" style={{ color: 'rgb(var(--bad))' }}>
                {listError}
              </p>
            ) : null}

            <div>
              <label className="mb-1 block text-2xs font-medium uppercase tracking-wider text-fg-subtle">
                API key (optional)
              </label>
              <input
                type="password"
                className="input font-mono"
                autoComplete="off"
                value={apiKey}
                disabled={disabled}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="Usually unused for Ollama"
              />
            </div>

            {formError ? (
              <p className="text-xs" style={{ color: 'rgb(var(--bad))' }}>
                {formError}
              </p>
            ) : null}
            {formSuccess ? (
              <p className="text-xs" style={{ color: 'rgb(var(--ok))' }}>
                {formSuccess}
              </p>
            ) : null}

            <button
              type="button"
              className="btn btn-primary disabled:opacity-50"
              disabled={disabled || saving || !model.trim()}
              onClick={() => void handleSave()}
            >
              {saving ? 'Saving…' : 'Save local LLM'}
            </button>
          </>
        )}
      </div>
    </div>
  )
}
