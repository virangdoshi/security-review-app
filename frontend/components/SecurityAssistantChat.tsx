'use client'

import { FormEvent, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import { PaperAirplaneIcon } from '@heroicons/react/24/outline'
import { apiClient, apiJson, ApiError } from '@/lib/apiClient'

type ChatTurn = {
  id: string
  role: 'user' | 'assistant'
  content: string
}

type ChatApiResponse = {
  response: string
  timestamp?: string
}

export default function SecurityAssistantChat() {
  const searchParams = useSearchParams()
  const analysisId = searchParams.get('analysis_id')
  const [messages, setMessages] = useState<ChatTurn[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [analysisContext, setAnalysisContext] = useState<Record<string, unknown> | null>(
    null
  )
  const [contextLabel, setContextLabel] = useState<string | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, sending])

  useEffect(() => {
    if (!analysisId) {
      setAnalysisContext(null)
      setContextLabel(null)
      return
    }
    let cancelled = false
    ;(async () => {
      try {
        const res = await apiClient(`/api/analysis/analyze/${analysisId}`)
        if (!res.ok) return
        const data = await res.json()
        if (cancelled) return
        setAnalysisContext(data)
        setContextLabel(data.document_title || data.analysis_id || analysisId)
      } catch {
        if (!cancelled) {
          setAnalysisContext(null)
          setContextLabel(null)
        }
      }
    })()
    return () => {
      cancelled = true
    }
  }, [analysisId])

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    const text = input.trim()
    if (!text || sending) return

    const userTurn: ChatTurn = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: text,
    }
    const history = [...messages, userTurn].map((m) => ({
      role: m.role,
      content: m.content,
    }))

    setMessages((prev) => [...prev, userTurn])
    setInput('')
    setSending(true)
    setError(null)

    try {
      const data = await apiJson<ChatApiResponse>('/api/chat', {
        method: 'POST',
        body: JSON.stringify({
          message: text,
          chat_history: history.slice(0, -1),
          analysis_context: analysisContext || undefined,
        }),
      })
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          content: data.response || '(No response)',
        },
      ])
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : 'Failed to get a response'
      setError(msg)
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="panel flex flex-col min-h-[28rem] max-h-[min(70vh,40rem)]">
      <div className="panel-header">
        Security assistant
        {contextLabel ? (
          <span className="ml-2 font-normal normal-case tracking-normal text-fg-muted">
            · context: {contextLabel}
          </span>
        ) : null}
      </div>
      <div className="panel-body flex-1 overflow-y-auto space-y-3">
        {messages.length === 0 && !sending && (
          <p className="text-sm text-fg-muted">
            Ask about design reviews, threats, controls, or findings. Uses your configured LLM
            provider from Settings.
          </p>
        )}
        {messages.map((m) => (
          <div
            key={m.id}
            className={`rounded-md px-3 py-2 text-sm whitespace-pre-wrap ${
              m.role === 'user'
                ? 'bg-panel-2 text-fg ml-8'
                : 'border border-border text-fg mr-8'
            }`}
          >
            <div className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1">
              {m.role === 'user' ? 'You' : 'Assistant'}
            </div>
            {m.content}
          </div>
        ))}
        {sending && <div className="text-xs text-fg-muted mr-8">Thinking…</div>}
        <div ref={bottomRef} />
      </div>
      {error && (
        <div
          className="px-3 py-2 text-sm text-[rgb(var(--bad))] border-t border-border"
          role="alert"
          data-testid="chat-error"
        >
          {error}
        </div>
      )}
      <form onSubmit={onSubmit} className="flex gap-2 p-3 border-t border-border">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask a security question…"
          className="input flex-1"
          disabled={sending}
          data-testid="chat-input"
          autoComplete="off"
        />
        <button
          type="submit"
          className="btn btn-primary"
          disabled={sending || !input.trim()}
          data-testid="chat-send"
        >
          <PaperAirplaneIcon className="w-4 h-4" />
          Send
        </button>
      </form>
    </div>
  )
}
