'use client'

import React from 'react'
import { Shield, Skull, Lock, AlertTriangle, Eye, TrendingUp, type LucideIcon } from 'lucide-react'

interface Threat {
  id?: string
  title?: string
  category: string
  description: string
  component?: string
  likelihood: string
  impact: string
  stride_category?: string
  owasp_category?: string
  cwe_id?: string
  mitre_technique?: string
}

interface ThreatModelTableProps {
  threats: Threat[]
  /** Legacy prop, kept for callsite compatibility. Styling is now token-driven. */
  darkMode?: boolean
}

function strideIcon(category: string): LucideIcon {
  const icons: Record<string, LucideIcon> = {
    Spoofing: Shield,
    Tampering: AlertTriangle,
    Repudiation: Eye,
    'Information Disclosure': Lock,
    'Denial of Service': Skull,
    'Elevation of Privilege': TrendingUp,
  }
  return icons[category] || Shield
}

function likelihoodBadge(likelihood: string) {
  const l = likelihood?.toLowerCase() || ''
  if (l.includes('very_high') || l.includes('high')) return 'badge-bad'
  if (l.includes('medium')) return 'badge-warn'
  return 'badge-ok'
}

function impactBadge(impact: string) {
  const l = impact?.toLowerCase() || ''
  if (l.includes('very_high') || l.includes('high')) return 'badge-bad'
  if (l.includes('medium')) return 'badge-warn'
  return 'badge-accent'
}

export default function ThreatModelTable({ threats }: ThreatModelTableProps) {
  return (
    <div className="panel overflow-hidden">
      <div className="overflow-x-auto">
        <table className="data-table">
          <thead>
            <tr>
              <th>STRIDE</th>
              <th>Threat</th>
              <th>Component</th>
              <th>Likelihood</th>
              <th>Impact</th>
              <th>Mappings</th>
            </tr>
          </thead>
          <tbody>
            {threats.map((threat, index) => {
              const Icon = strideIcon(threat.stride_category || threat.category)
              return (
                <tr key={threat.id || index}>
                  <td>
                    <div className="flex items-center gap-2">
                      <Icon size={14} className="text-fg-subtle" />
                      <span className="font-medium text-fg">
                        {threat.stride_category || threat.category}
                      </span>
                    </div>
                  </td>
                  <td>
                    <div className="text-fg-muted max-w-md">
                      {threat.title || threat.description.substring(0, 60) + '…'}
                    </div>
                  </td>
                  <td>
                    <span className="badge badge-neutral font-mono">
                      {threat.component || 'N/A'}
                    </span>
                  </td>
                  <td>
                    <span className={`badge ${likelihoodBadge(threat.likelihood)}`}>
                      {threat.likelihood}
                    </span>
                  </td>
                  <td>
                    <span className={`badge ${impactBadge(threat.impact)}`}>
                      {threat.impact}
                    </span>
                  </td>
                  <td>
                    <div className="flex flex-wrap gap-1">
                      {threat.owasp_category && (
                        <span className="badge badge-accent">OWASP</span>
                      )}
                      {threat.cwe_id && (
                        <span className="badge badge-accent font-mono">{threat.cwe_id}</span>
                      )}
                      {threat.mitre_technique && (
                        <span className="badge badge-bad font-mono">{threat.mitre_technique}</span>
                      )}
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
