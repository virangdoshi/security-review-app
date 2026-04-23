'use client'

import React, { useState } from 'react'
import {
  Activity,
  AlertCircle,
  CheckCircle,
  FileText,
  Shield,
  Clock,
  BarChart3,
  TrendingUp,
  Settings,
} from 'lucide-react'
import { formatToLocalDateTime } from '../lib/dateUtils'
import RiskGauge from './RiskGauge'
import DiagramViewer from './DiagramViewer'
import FindingCardAccordion from './FindingCardAccordion'
import ThreatModelTable from './ThreatModelTable'
import FrameworkDashboard from './FrameworkDashboard'
import ComplianceGapPanel from './ComplianceGapPanel'
import ArchitectureVisualization from './ArchitectureVisualization'
import BusinessImpactDashboard from './BusinessImpactDashboard'
import RemediationTimeline from './RemediationTimeline'
import PerformanceTransparencyPanel from './PerformanceTransparencyPanel'
import EnhancedRawOutputViewer from './EnhancedRawOutputViewer'

interface ReportViewProps {
  analysis: any
  /** Legacy prop kept for the children that still consume it. */
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
}

type TabId =
  | 'overview'
  | 'frameworks'
  | 'compliance'
  | 'architecture'
  | 'impact'
  | 'remediation'
  | 'performance'
  | 'raw'

const TABS: Array<{ id: TabId; label: string; icon: React.ReactNode }> = [
  { id: 'overview',     label: 'Overview',        icon: <BarChart3 size={14} /> },
  { id: 'frameworks',   label: 'Frameworks',      icon: <Shield size={14} /> },
  { id: 'compliance',   label: 'Compliance',      icon: <CheckCircle size={14} /> },
  { id: 'architecture', label: 'Architecture',    icon: <Settings size={14} /> },
  { id: 'impact',       label: 'Business impact', icon: <TrendingUp size={14} /> },
  { id: 'remediation',  label: 'Remediation',     icon: <Clock size={14} /> },
  { id: 'performance',  label: 'Performance',     icon: <Activity size={14} /> },
  { id: 'raw',          label: 'Raw output',      icon: <FileText size={14} /> },
]

export default function ReportView({ analysis, darkMode = false }: ReportViewProps) {
  const [activeTab, setActiveTab] = useState<TabId>('overview')

  const calculateRiskScore = () => {
    if (!analysis?.findings) return 0
    const crit = analysis.findings.filter((f: any) => f.severity === 'critical').length
    const high = analysis.findings.filter((f: any) => f.severity === 'high').length
    const med  = analysis.findings.filter((f: any) => f.severity === 'medium').length
    return parseFloat(Math.min(10, (crit * 3 + high * 2 + med) / 2).toFixed(1))
  }

  const riskScore = calculateRiskScore()
  const totalFindings = analysis?.findings?.length || 0
  const criticalFindings =
    analysis?.findings?.filter((f: any) => f.severity === 'critical').length || 0
  const complianceStatus: 'PASS' | 'FAIL' = criticalFindings === 0 ? 'PASS' : 'FAIL'

  const diagramCode =
    analysis?.diagram ||
    `
graph TD
    A[User] -->|HTTPS| B[Load Balancer]
    B --> C[API Gateway]
    C --> D[Auth Service]
    C --> E[Application Server]
    E --> F[(Database)]
    E --> G[Cache]
    `

  return (
    <div className="space-y-4">
      {/* Tab bar */}
      <div className="panel px-1.5 py-1.5">
        <div className="flex flex-wrap gap-1">
          {TABS.map((tab) => {
            const isActive = activeTab === tab.id
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-1.5 px-2.5 h-7 rounded-md text-xs font-medium transition-colors ${
                  isActive
                    ? 'bg-[rgb(var(--accent)/0.12)] text-[rgb(var(--accent))]'
                    : 'text-fg-muted hover:bg-panel-2 hover:text-fg'
                }`}
              >
                {tab.icon}
                <span>{tab.label}</span>
              </button>
            )
          })}
        </div>
      </div>

      {/* Overview */}
      {activeTab === 'overview' && (
        <div className="space-y-4">
          {/* Hero: risk gauge + key stats */}
          <div className="panel relative">
            {analysis?.duration_seconds && (
              <div className="absolute top-2 right-3 text-2xs text-fg-subtle flex items-center gap-1">
                <Clock size={10} />
                {analysis.duration_seconds.toFixed(1)}s
              </div>
            )}
            <div className="panel-body grid grid-cols-1 lg:grid-cols-3 gap-4 items-center">
              <div className="flex justify-center lg:justify-start">
                <RiskGauge score={riskScore} darkMode={darkMode} />
              </div>
              <div className="lg:col-span-2 grid grid-cols-1 sm:grid-cols-3 gap-3">
                <HeroStat
                  label="Total findings"
                  value={totalFindings}
                  icon={<FileText size={14} />}
                  tone="accent"
                />
                <HeroStat
                  label="Critical issues"
                  value={criticalFindings}
                  icon={<AlertCircle size={14} />}
                  tone={criticalFindings > 0 ? 'bad' : 'ok'}
                />
                <HeroStat
                  label="Compliance"
                  value={complianceStatus}
                  icon={
                    complianceStatus === 'PASS' ? (
                      <CheckCircle size={14} />
                    ) : (
                      <AlertCircle size={14} />
                    )
                  }
                  tone={complianceStatus === 'PASS' ? 'ok' : 'bad'}
                />
              </div>
            </div>
          </div>

          {/* Performance */}
          {analysis?.duration_seconds && (
            <div className="panel">
              <div className="panel-header">
                <span>Performance metrics</span>
              </div>
              <div className="panel-body grid grid-cols-2 md:grid-cols-4 gap-3">
                <PerfStat value={`${analysis.duration_seconds.toFixed(1)}s`} label="Total duration" />
                {analysis.processing_duration_seconds && (
                  <PerfStat
                    value={`${analysis.processing_duration_seconds.toFixed(1)}s`}
                    label="Processing"
                  />
                )}
                {analysis.setup_duration_seconds && (
                  <PerfStat
                    value={`${analysis.setup_duration_seconds.toFixed(1)}s`}
                    label="Setup"
                  />
                )}
                <PerfStat value={analysis.components?.length || 0} label="Components" />
              </div>
              {analysis.started_at && analysis.completed_at && (
                <div className="px-4 py-2 border-t border-border text-2xs font-mono tabular text-fg-subtle">
                  Started {formatToLocalDateTime(analysis.started_at)} · Completed{' '}
                  {formatToLocalDateTime(analysis.completed_at)}
                </div>
              )}
            </div>
          )}

          {/* Executive summary */}
          {analysis?.summary?.executive_summary && (
            <div className="panel">
              <div className="panel-header">
                <span>Executive summary</span>
              </div>
              <div className="panel-body">
                <p className="text-sm text-fg-muted leading-relaxed">
                  {analysis.summary.executive_summary}
                </p>
              </div>
            </div>
          )}

          {/* Architecture diagram */}
          <div className="panel">
            <div className="panel-header">
              <span>System architecture blueprint</span>
            </div>
            <div className="panel-body">
              <DiagramViewer diagramCode={diagramCode} darkMode={darkMode} />
            </div>
          </div>

          {/* Threat model */}
          {analysis?.threats?.length > 0 && (
            <div>
              <div className="flex items-center justify-between mb-2">
                <h2 className="text-sm font-semibold text-fg flex items-center gap-2">
                  <Shield size={14} className="text-[rgb(var(--bad))]" />
                  STRIDE threat model
                </h2>
                <span className="badge badge-neutral">
                  {analysis.threats.length} threats
                </span>
              </div>
              <ThreatModelTable threats={analysis.threats} />
            </div>
          )}

          {/* Findings */}
          {analysis?.findings?.length > 0 && (
            <div>
              <div className="flex items-center justify-between mb-2 gap-2 flex-wrap">
                <h2 className="text-sm font-semibold text-fg flex items-center gap-2">
                  <AlertCircle size={14} className="text-[rgb(var(--warn))]" />
                  Security findings
                </h2>
                <div className="flex gap-1.5">
                  <span className="badge badge-crit">
                    {analysis.findings.filter((f: any) => f.severity === 'critical').length}{' '}
                    Critical
                  </span>
                  <span className="badge badge-bad">
                    {analysis.findings.filter((f: any) => f.severity === 'high').length} High
                  </span>
                  <span className="badge badge-warn">
                    {analysis.findings.filter((f: any) => f.severity === 'medium').length} Medium
                  </span>
                </div>
              </div>
              <div className="space-y-2">
                {analysis.findings.map((finding: any) => (
                  <FindingCardAccordion
                    key={finding.id}
                    finding={finding}
                    darkMode={darkMode}
                  />
                ))}
              </div>
            </div>
          )}

          {/* Components */}
          {analysis?.components?.length > 0 && (
            <div className="panel">
              <div className="panel-header">
                <span>System components</span>
              </div>
              <div className="panel-body grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                {analysis.components.map((component: any, index: number) => (
                  <div
                    key={component.id || index}
                    className="rounded-md border border-border bg-panel-2 p-3"
                  >
                    <div className="text-sm font-medium text-fg">{component.name}</div>
                    <div className="mt-1 inline-flex text-2xs px-1.5 py-0.5 rounded bg-panel border border-border text-fg-muted font-mono">
                      {component.type}
                    </div>
                    {component.description && (
                      <p className="mt-2 text-xs text-fg-muted leading-relaxed">
                        {component.description}
                      </p>
                    )}
                    {component.related_features?.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1">
                        {component.related_features.map((feature: string, idx: number) => (
                          <span key={idx} className="badge badge-accent !text-[10px]">
                            {feature}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {activeTab === 'frameworks' && (
        <FrameworkDashboard analysis={analysis} darkMode={darkMode} />
      )}
      {activeTab === 'compliance' && (
        <ComplianceGapPanel analysis={analysis} darkMode={darkMode} />
      )}
      {activeTab === 'architecture' && (
        <ArchitectureVisualization analysis={analysis} darkMode={darkMode} />
      )}
      {activeTab === 'impact' && (
        <BusinessImpactDashboard analysis={analysis} darkMode={darkMode} />
      )}
      {activeTab === 'remediation' && (
        <RemediationTimeline analysis={analysis} darkMode={darkMode} />
      )}
      {activeTab === 'performance' && (
        <PerformanceTransparencyPanel analysis={analysis} darkMode={darkMode} />
      )}
      {activeTab === 'raw' && (
        <EnhancedRawOutputViewer analysis={analysis} darkMode={darkMode} />
      )}
    </div>
  )
}

function HeroStat({
  label,
  value,
  icon,
  tone,
}: {
  label: string
  value: number | string
  icon: React.ReactNode
  tone: 'accent' | 'ok' | 'warn' | 'bad'
}) {
  const toneFg: Record<string, string> = {
    accent: 'rgb(var(--accent))',
    ok:     'rgb(var(--ok))',
    warn:   'rgb(var(--warn))',
    bad:    'rgb(var(--bad))',
  }
  return (
    <div className="rounded-md border border-border bg-panel-2 p-3">
      <div className="flex items-center gap-2 mb-1 text-fg-muted">
        <span style={{ color: toneFg[tone] }}>{icon}</span>
        <span className="text-2xs font-semibold uppercase tracking-wider">{label}</span>
      </div>
      <div className="text-2xl font-semibold tabular" style={{ color: toneFg[tone] }}>
        {value}
      </div>
    </div>
  )
}

function PerfStat({ value, label }: { value: number | string; label: string }) {
  return (
    <div className="rounded-md border border-border bg-panel-2 p-3">
      <div className="text-lg font-semibold text-fg tabular font-mono">{value}</div>
      <div className="text-2xs text-fg-muted">{label}</div>
    </div>
  )
}
