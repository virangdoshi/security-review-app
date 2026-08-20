'use client'

import { ClockIcon } from '@heroicons/react/24/outline'

export type AnalysisLiveStatus = {
  status: string
  message?: string | null
  progress?: number | null
  started_at?: string | null
  completed_at?: string | null
  elapsed_seconds?: number | null
  findings_count?: number | null
  components_count?: number | null
  failure_reason?: string | null
}

function isRunning(status: string) {
  const s = status.toLowerCase()
  return (
    s === 'pending' ||
    s === 'processing' ||
    s === 'in_progress' ||
    s === 'running'
  )
}

function formatElapsed(seconds?: number | null): string {
  if (seconds == null || Number.isNaN(seconds)) return '—'
  const s = Math.max(0, Math.floor(seconds))
  const m = Math.floor(s / 60)
  const r = s % 60
  return m > 0 ? `${m}m ${r}s` : `${r}s`
}

function statusLabel(status: string): string {
  switch (status.toLowerCase()) {
    case 'pending':
      return 'Queued'
    case 'processing':
    case 'in_progress':
    case 'running':
      return 'In progress'
    case 'completed':
      return 'Completed'
    case 'failed':
      return 'Failed'
    default:
      return status || 'Unknown'
  }
}

function statusTone(status: string): 'warn' | 'ok' | 'bad' | 'accent' {
  const s = status.toLowerCase()
  if (isRunning(s)) return 'warn'
  if (s === 'completed') return 'ok'
  if (s === 'failed') return 'bad'
  return 'accent'
}

type Props = {
  live: AnalysisLiveStatus
  /** Compact variant for inline banners */
  compact?: boolean
}

export default function AnalysisStatusPanel({ live, compact = false }: Props) {
  const status = (live.status || 'unknown').toLowerCase()
  const tone = statusTone(status)
  const running = isRunning(status)
  const progress =
    typeof live.progress === 'number' && !Number.isNaN(live.progress)
      ? Math.max(0, Math.min(100, live.progress))
      : running
        ? 10
        : status === 'completed' || status === 'failed'
          ? 100
          : 0
  const message =
    live.failure_reason ||
    live.message ||
    (running ? 'Security review is running…' : statusLabel(status))

  return (
    <div
      className={compact ? 'panel p-3' : 'panel p-4'}
      style={{
        borderColor: `rgb(var(--${tone}) / 0.4)`,
        background: `rgb(var(--${tone}) / 0.05)`,
      }}
      data-testid="analysis-status-panel"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 flex-wrap">
            {running ? (
              <span className="w-3 h-3 rounded-full border-2 border-border border-t-accent animate-spin flex-shrink-0" />
            ) : null}
            <span className={`badge badge-${tone}`}>{statusLabel(status)}</span>
            <span className="text-sm font-medium text-fg truncate">{message}</span>
          </div>
          {!compact ? (
            <p className="text-xs text-fg-muted mt-1.5">
              {running
                ? 'This page refreshes automatically every few seconds.'
                : status === 'failed'
                  ? 'Check the failure reason above, then retry from the document workflow.'
                  : 'Results are ready below.'}
            </p>
          ) : null}
        </div>
        <div className="text-2xs text-fg-subtle font-mono tabular flex items-center gap-1 flex-shrink-0">
          <ClockIcon className="w-3.5 h-3.5" />
          {formatElapsed(live.elapsed_seconds)}
        </div>
      </div>

      {running || progress > 0 ? (
        <div className="mt-3">
          <div className="h-1.5 rounded-full bg-panel-2 border border-border overflow-hidden">
            <div
              className="h-full transition-all duration-500"
              style={{
                width: `${progress}%`,
                background: `rgb(var(--${tone}))`,
              }}
            />
          </div>
          <div className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-2xs text-fg-subtle">
            <span className="font-mono tabular">{Math.round(progress)}%</span>
            {live.started_at ? (
              <span>Started {new Date(live.started_at).toLocaleTimeString()}</span>
            ) : null}
            {typeof live.findings_count === 'number' && !running ? (
              <span>{live.findings_count} findings</span>
            ) : null}
            {typeof live.components_count === 'number' && !running ? (
              <span>{live.components_count} components</span>
            ) : null}
          </div>
        </div>
      ) : null}
    </div>
  )
}

export { isRunning as isAnalysisRunning }
