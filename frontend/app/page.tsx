'use client'

import { useEffect, useMemo, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  ShieldCheckIcon,
  DocumentTextIcon,
  ExclamationTriangleIcon,
  ArrowTopRightOnSquareIcon,
  ArrowPathIcon,
  PlusIcon,
  ArrowUpRightIcon,
  ArrowDownRightIcon,
  LinkIcon,
  HomeIcon,
  ChevronRightIcon,
} from '@heroicons/react/24/outline'
import Header from '@/components/Header'
import SidebarNavigation from '@/components/SidebarNavigation'
import ErrorBoundary from '@/components/ErrorBoundary'
import { apiClient } from '@/lib/apiClient'
import { getRelativeTime } from '@/lib/dateUtils'
import Link from 'next/link'

// ---------- Types ----------

type Finding = { severity?: string }
type Analysis = {
  id?: string
  analysis_id?: string
  document_id?: string
  filename?: string
  document_title?: string
  timestamp?: string | number | Date
  status?: string
  findings?: Finding[]
  threats?: unknown[]
  overall_score?: number
}

function analysisHrefId(a: Analysis): string | null {
  const id = (a.analysis_id || a.id || '').trim()
  return id || null
}

type SevKey = 'critical' | 'high' | 'medium' | 'low'

type IntegrationApiRow = {
  integration_name: string
  integration_type?: string
  connection_status?: string
  last_sync?: string | null
  document_count?: number
}

// ---------- Page ----------

export default function Home() {
  const router = useRouter()
  const [recentAnalyses, setRecentAnalyses] = useState<Analysis[]>([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [integrations, setIntegrations] = useState<IntegrationApiRow[]>([])
  const [integrationsLoading, setIntegrationsLoading] = useState(true)

  const fetchAnalyses = async (opts?: { silent?: boolean }) => {
    const silent = opts?.silent === true
    try {
      if (silent) setRefreshing(true)
      else setLoading(true)
      const res = await apiClient('/api/analysis/analyses')
      if (res.ok) {
        const data = await res.json()
        const parsed = Array.isArray(data) ? data : data.analyses || []
        setRecentAnalyses(parsed as Analysis[])
      } else {
        setRecentAnalyses([])
      }
    } catch {
      setRecentAnalyses([])
    } finally {
      if (silent) setRefreshing(false)
      else setLoading(false)
    }
  }

  const fetchIntegrations = async () => {
    try {
      setIntegrationsLoading(true)
      const res = await apiClient('/api/integrations')
      if (res.ok) {
        const data = await res.json()
        setIntegrations(Array.isArray(data?.integrations) ? data.integrations : [])
      } else {
        setIntegrations([])
      }
    } catch {
      setIntegrations([])
    } finally {
      setIntegrationsLoading(false)
    }
  }

  useEffect(() => {
    fetchAnalyses()
    fetchIntegrations()
  }, [])

  // ---------- Derived metrics ----------

  const metrics = useMemo(() => {
    const uniqueDocs = new Set(
      recentAnalyses.map((a) => a.document_id).filter(Boolean)
    )
    const completed = recentAnalyses.filter(
      (a) => !a.status || a.status === 'completed'
    )
    const findings = recentAnalyses.flatMap((a) => a.findings ?? [])
    const sev: Record<SevKey, number> = { critical: 0, high: 0, medium: 0, low: 0 }
    for (const f of findings) {
      const k = (f.severity || '').toLowerCase() as SevKey
      if (k in sev) sev[k] += 1
    }
    const avgScore =
      recentAnalyses.length === 0
        ? 0
        : Math.round(
            recentAnalyses.reduce((sum, a) => {
              if (typeof a.overall_score === 'number') return sum + a.overall_score
              const threatCount = (a.threats?.length ?? 0) as number
              return sum + Math.max(20, 100 - threatCount * 4)
            }, 0) / recentAnalyses.length
          )

    return {
      ingested: uniqueDocs.size,
      analyzed: completed.length,
      findings: findings.length,
      sev,
      avgScore,
    }
  }, [recentAnalyses])

  const recent = recentAnalyses.slice(0, 8)

  return (
    <div className="flex h-screen overflow-hidden bg-bg">
      <SidebarNavigation />
      <div className="flex-1 flex flex-col overflow-hidden">
        <Header />

        <main className="flex-1 overflow-y-auto">
          <div className="max-w-[1400px] mx-auto px-4 lg:px-6 py-4 space-y-4">
            <nav
              className="flex items-center gap-1.5 text-xs text-fg-subtle"
              aria-label="Breadcrumb"
            >
              <HomeIcon className="w-3.5 h-3.5" aria-hidden />
              <ChevronRightIcon className="w-3 h-3" aria-hidden />
              <span className="text-fg font-medium" aria-current="page">
                Dashboard
              </span>
            </nav>

            {/* ---------- Page title row ---------- */}
            <div className="flex items-center justify-between gap-3">
              <div>
                <h1 className="text-base font-semibold text-fg leading-tight">
                  Security posture
                </h1>
                <p className="text-xs text-fg-muted mt-0.5">
                  Live overview across all reviewed documents and integrations.
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => fetchAnalyses({ silent: true })}
                  disabled={refreshing || loading}
                  className="btn btn-secondary"
                >
                  <ArrowPathIcon
                    className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`}
                  />
                  Refresh
                </button>
                <button
                  type="button"
                  onClick={() => router.push('/documents')}
                  className="btn btn-primary"
                >
                  <PlusIcon className="w-3.5 h-3.5" />
                  New review
                </button>
              </div>
            </div>

            {/* ---------- KPI strip ---------- */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <Kpi
                label="Documents ingested"
                value={metrics.ingested}
                delta="+2 this week"
                deltaDir="up"
                loading={loading}
                icon={<DocumentTextIcon className="w-3.5 h-3.5" />}
              />
              <Kpi
                label="Reviews completed"
                value={metrics.analyzed}
                delta={metrics.analyzed > 0 ? '100% success' : '—'}
                deltaDir={metrics.analyzed > 0 ? 'up' : 'flat'}
                loading={loading}
                icon={<ShieldCheckIcon className="w-3.5 h-3.5" />}
              />
              <Kpi
                label="Findings identified"
                value={metrics.findings}
                delta={metrics.sev.critical > 0 ? `${metrics.sev.critical} critical` : 'No critical'}
                deltaDir={metrics.sev.critical > 0 ? 'down' : 'up'}
                loading={loading}
                icon={<ExclamationTriangleIcon className="w-3.5 h-3.5" />}
              />
              <Kpi
                label="Avg. posture score"
                value={metrics.avgScore || '—'}
                suffix={metrics.avgScore ? '/100' : undefined}
                delta={
                  metrics.avgScore >= 80
                    ? 'Healthy'
                    : metrics.avgScore >= 60
                    ? 'Watch'
                    : metrics.avgScore > 0
                    ? 'At risk'
                    : '—'
                }
                deltaDir={
                  metrics.avgScore >= 80 ? 'up' : metrics.avgScore >= 60 ? 'flat' : 'down'
                }
                loading={loading}
              />
            </div>

            {/* ---------- Severity + Integrations ---------- */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-3">
              <div className="panel lg:col-span-2">
                <div className="panel-header">
                  <span>Finding severity</span>
                  <span className="text-fg-subtle normal-case tracking-normal font-normal">
                    {metrics.findings} total
                  </span>
                </div>
                <div className="panel-body">
                  <SeverityBar sev={metrics.sev} total={metrics.findings} />
                  <div className="mt-4 grid grid-cols-4 gap-3">
                    <SevCell label="Critical" count={metrics.sev.critical} tone="crit" />
                    <SevCell label="High"     count={metrics.sev.high}     tone="bad" />
                    <SevCell label="Medium"   count={metrics.sev.medium}   tone="warn" />
                    <SevCell label="Low"      count={metrics.sev.low}      tone="ok" />
                  </div>
                </div>
              </div>

              <div className="panel">
                <div className="panel-header">
                  <span>Integrations</span>
                  <a
                    href="/integrations"
                    className="text-fg-subtle hover:text-fg transition-colors normal-case tracking-normal font-normal"
                  >
                    Manage →
                  </a>
                </div>
                {integrationsLoading ? (
                  <div className="p-3 space-y-2">
                    {[...Array(3)].map((_, i) => (
                      <div key={i} className="h-10 rounded skeleton" />
                    ))}
                  </div>
                ) : integrations.length === 0 ? (
                  <div className="px-4 py-6 text-center">
                    <div className="text-sm font-medium text-fg">No integrations connected</div>
                    <div className="text-xs text-fg-muted mt-1 mb-3">
                      Connect Confluence or Notion to enrich reviews.
                    </div>
                    <a href="/integrations" className="btn btn-secondary mx-auto">
                      <LinkIcon className="w-3.5 h-3.5" />
                      Connect
                    </a>
                  </div>
                ) : (
                  <ul className="divide-y divide-border">
                    {integrations.map((i) => (
                      <IntegrationRow key={i.integration_name} row={i} />
                    ))}
                  </ul>
                )}
              </div>
            </div>

            {/* ---------- Recent reviews table ---------- */}
            <div className="panel">
              <div className="panel-header">
                <span>Recent reviews</span>
                <Link
                  href="/reviews"
                  className="text-fg-subtle hover:text-fg transition-colors normal-case tracking-normal font-normal inline-flex items-center gap-1"
                >
                  View all <ArrowTopRightOnSquareIcon className="w-3 h-3" />
                </Link>
              </div>

              {loading ? (
                <div className="p-4 space-y-2">
                  {[...Array(4)].map((_, i) => (
                    <div key={i} className="h-8 rounded skeleton" />
                  ))}
                </div>
              ) : recent.length === 0 ? (
                <EmptyState
                  title="No reviews yet"
                  body="Upload a design doc or PRD to run your first security review."
                  cta="Start a review"
                  onCta={() => router.push('/documents')}
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Document</th>
                        <th>Status</th>
                        <th className="text-right">Findings</th>
                        <th className="text-right">Score</th>
                        <th className="text-right">When</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {recent.map((a, i) => {
                        const total = a.findings?.length ?? 0
                        const crit = a.findings?.filter((f) => f.severity === 'critical' || f.severity === 'high').length ?? 0
                        const score = typeof a.overall_score === 'number' ? a.overall_score : null
                        const reviewId = analysisHrefId(a)
                        return (
                          <tr
                            key={reviewId || i}
                            className={reviewId ? 'cursor-pointer' : undefined}
                            onClick={() =>
                              reviewId && router.push(`/reviews/${reviewId}`)
                            }
                          >
                            <td>
                              <div className="flex items-center gap-2">
                                <DocumentTextIcon className="w-4 h-4 text-fg-subtle flex-shrink-0" />
                                <span className="truncate max-w-[320px]">
                                  {a.filename || a.document_title || a.document_id || `Review #${i + 1}`}
                                </span>
                              </div>
                            </td>
                            <td>
                              <StatusBadge status={a.status} />
                            </td>
                            <td className="text-right font-mono">
                              {total > 0 ? (
                                <span>
                                  {total}
                                  {crit > 0 && (
                                    <span className="ml-1 badge badge-crit !py-0">{crit} high+</span>
                                  )}
                                </span>
                              ) : (
                                <span className="text-fg-subtle">—</span>
                              )}
                            </td>
                            <td className="text-right font-mono">
                              {score != null ? (
                                <span className={scoreClass(score)}>{score}</span>
                              ) : (
                                <span className="text-fg-subtle">—</span>
                              )}
                            </td>
                            <td className="text-right text-fg-muted text-xs">
                              {a.timestamp ? getRelativeTime(String(a.timestamp)) : '—'}
                            </td>
                            <td className="text-right">
                              <ArrowTopRightOnSquareIcon className="w-3.5 h-3.5 text-fg-subtle" />
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <ErrorBoundary>
              <div />
            </ErrorBoundary>
          </div>
        </main>
      </div>
    </div>
  )
}

// ---------- Sub-components ----------

function Kpi({
  label,
  value,
  suffix,
  delta,
  deltaDir,
  icon,
  loading,
}: {
  label: string
  value: number | string
  suffix?: string
  delta?: string
  deltaDir?: 'up' | 'down' | 'flat'
  icon?: React.ReactNode
  loading?: boolean
}) {
  return (
    <div className="kpi">
      <div className="flex items-center justify-between">
        <span className="kpi-label">{label}</span>
        {icon && <span className="text-fg-subtle">{icon}</span>}
      </div>
      <div className="kpi-value">
        {loading ? (
          <span className="inline-block h-6 w-14 rounded skeleton" />
        ) : (
          <>
            {value}
            {suffix && <span className="text-fg-muted text-base ml-0.5">{suffix}</span>}
          </>
        )}
      </div>
      {delta && !loading && (
        <div
          className={`kpi-delta ${
            deltaDir === 'up' ? 'kpi-delta-up' : deltaDir === 'down' ? 'kpi-delta-down' : 'text-fg-muted'
          }`}
        >
          {deltaDir === 'up' && <ArrowUpRightIcon className="w-3 h-3" />}
          {deltaDir === 'down' && <ArrowDownRightIcon className="w-3 h-3" />}
          {delta}
        </div>
      )}
    </div>
  )
}

function SeverityBar({
  sev,
  total,
}: {
  sev: Record<SevKey, number>
  total: number
}) {
  if (total === 0) {
    return (
      <div className="h-2 rounded-full bg-panel-2 border border-border flex items-center justify-center text-2xs text-fg-subtle">
        No findings yet
      </div>
    )
  }
  const pct = (n: number) => (n / total) * 100
  return (
    <div className="h-2 rounded-full overflow-hidden flex bg-panel-2 border border-border">
      <span style={{ width: `${pct(sev.critical)}%`, background: 'rgb(var(--crit))' }} />
      <span style={{ width: `${pct(sev.high)}%`,     background: 'rgb(var(--bad))' }} />
      <span style={{ width: `${pct(sev.medium)}%`,   background: 'rgb(var(--warn))' }} />
      <span style={{ width: `${pct(sev.low)}%`,      background: 'rgb(var(--ok))' }} />
    </div>
  )
}

function SevCell({
  label,
  count,
  tone,
}: {
  label: string
  count: number
  tone: 'crit' | 'bad' | 'warn' | 'ok'
}) {
  return (
    <div className="rounded-md border border-border bg-panel-2 px-3 py-2">
      <div className="flex items-center gap-1.5">
        <span className={`sev-dot sev-dot-${tone}`} />
        <span className="text-2xs font-semibold uppercase tracking-wider text-fg-muted">
          {label}
        </span>
      </div>
      <div className="mt-1 text-lg font-semibold text-fg tabular">{count}</div>
    </div>
  )
}

const INTEGRATION_META: Record<string, { label: string; detail: string; tone: 'accent' | 'ok' | 'warn' | 'crit'; glyph: string }> = {
  confluence:   { label: 'Confluence',   detail: 'Knowledge base',    tone: 'accent', glyph: 'C' },
  notion:       { label: 'Notion',       detail: 'Docs + wiki',       tone: 'accent', glyph: 'N' },
  jira:         { label: 'Jira',         detail: 'Issue tracking',    tone: 'warn',   glyph: 'J' },
  github:       { label: 'GitHub',       detail: 'Code + docs',       tone: 'ok',     glyph: 'G' },
  google_drive: { label: 'Google Drive', detail: 'Shared documents',  tone: 'accent', glyph: 'D' },
}

function IntegrationRow({ row }: { row: IntegrationApiRow }) {
  const slug = row.integration_name?.split('::')[0]?.toLowerCase() ?? 'unknown'
  const meta = INTEGRATION_META[slug] ?? {
    label: row.integration_name,
    detail: row.integration_type || '—',
    tone: 'accent' as const,
    glyph: (row.integration_name?.[0] ?? '?').toUpperCase(),
  }

  const conn = (row.connection_status || '').toLowerCase()
  const status: 'ok' | 'warn' | 'bad' =
    conn === 'connected' || conn === 'ok'
      ? 'ok'
      : conn === 'degraded' || conn === 'syncing'
      ? 'warn'
      : 'bad'
  const statusLabel =
    status === 'ok' ? 'Connected' : status === 'warn' ? 'Degraded' : 'Disconnected'
  const statusBadge =
    status === 'ok' ? 'badge-ok' : status === 'warn' ? 'badge-warn' : 'badge-bad'

  const toneBg: Record<string, string> = {
    accent: 'rgb(var(--accent) / 0.15)',
    ok:     'rgb(var(--ok) / 0.15)',
    warn:   'rgb(var(--warn) / 0.18)',
    crit:   'rgb(var(--crit) / 0.15)',
  }
  const toneFg: Record<string, string> = {
    accent: 'rgb(var(--accent))',
    ok:     'rgb(var(--ok))',
    warn:   'rgb(var(--warn))',
    crit:   'rgb(var(--crit))',
  }

  const subtitle =
    typeof row.document_count === 'number' && row.document_count > 0
      ? `${row.document_count.toLocaleString()} docs · ${meta.detail}`
      : meta.detail

  return (
    <li className="flex items-center gap-3 px-4 py-2.5 hover:bg-panel-2 transition-colors">
      <div
        className="w-7 h-7 rounded flex items-center justify-center text-xs font-semibold flex-shrink-0"
        style={{ background: toneBg[meta.tone], color: toneFg[meta.tone] }}
      >
        {meta.glyph}
      </div>
      <div className="flex-1 min-w-0">
        <div className="text-sm font-medium text-fg truncate">{meta.label}</div>
        <div className="text-2xs text-fg-subtle truncate">{subtitle}</div>
      </div>
      <span className={`badge ${statusBadge}`}>
        <span className={`sev-dot sev-dot-${status}`} />
        {statusLabel}
      </span>
    </li>
  )
}

function StatusBadge({ status }: { status?: string }) {
  const s = (status || 'completed').toLowerCase()
  if (s === 'completed') return <span className="badge badge-ok">Completed</span>
  if (s === 'running' || s === 'processing' || s === 'in_progress')
    return <span className="badge badge-accent">Running</span>
  if (s === 'failed' || s === 'error') return <span className="badge badge-bad">Failed</span>
  if (s === 'pending' || s === 'queued') return <span className="badge badge-warn">Queued</span>
  return <span className="badge badge-neutral">{status}</span>
}

function EmptyState({
  title,
  body,
  cta,
  onCta,
}: {
  title: string
  body: string
  cta: string
  onCta: () => void
}) {
  return (
    <div className="px-6 py-10 text-center">
      <div
        className="inline-flex items-center justify-center h-9 w-9 rounded-md mb-3"
        style={{ background: 'rgb(var(--accent) / 0.12)', color: 'rgb(var(--accent))' }}
      >
        <LinkIcon className="w-4 h-4" />
      </div>
      <div className="text-sm font-medium text-fg">{title}</div>
      <div className="text-xs text-fg-muted mt-1 mb-4 max-w-sm mx-auto">{body}</div>
      <button type="button" onClick={onCta} className="btn btn-primary mx-auto">
        {cta}
      </button>
    </div>
  )
}

// ---------- helpers ----------

function scoreClass(score: number) {
  if (score >= 80) return 'text-[rgb(var(--ok))]'
  if (score >= 60) return 'text-[rgb(var(--warn))]'
  return 'text-[rgb(var(--bad))]'
}
