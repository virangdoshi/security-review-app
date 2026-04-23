'use client'

import React, { useState } from 'react'
import {
  ShieldCheckIcon,
  ExclamationTriangleIcon,
  CheckCircleIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  InformationCircleIcon,
} from '@heroicons/react/24/outline'

interface FrameworkDashboardProps {
  analysis: any
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
}

export default function FrameworkDashboard({ analysis }: FrameworkDashboardProps) {
  const [expandedFrameworks, setExpandedFrameworks] = useState<Set<string>>(new Set())

  const toggleFramework = (framework: string) => {
    const next = new Set(expandedFrameworks)
    if (next.has(framework)) next.delete(framework)
    else next.add(framework)
    setExpandedFrameworks(next)
  }

  const getFrameworkIcon = (framework: string) => {
    switch (framework) {
      case 'owasp':
        return <ShieldCheckIcon className="h-4 w-4" style={{ color: 'rgb(var(--accent))' }} />
      case 'mitre':
        return <ExclamationTriangleIcon className="h-4 w-4" style={{ color: 'rgb(var(--bad))' }} />
      case 'nist':
        return <CheckCircleIcon className="h-4 w-4" style={{ color: 'rgb(var(--accent))' }} />
      case 'cis':
        return <InformationCircleIcon className="h-4 w-4" style={{ color: 'rgb(var(--ok))' }} />
      default:
        return <ShieldCheckIcon className="h-4 w-4 text-fg-subtle" />
    }
  }

  const extractFrameworkData = () => {
    const findings = analysis?.findings || []

    const owaspCategories = findings.reduce((acc: any, finding: any) => {
      const categories = finding.owasp_categories || []
      categories.forEach((cat: string) => {
        if (!acc[cat]) {
          acc[cat] = { name: cat, findings: [], critical: 0, high: 0, medium: 0, low: 0 }
        }
        acc[cat].findings.push(finding)
        acc[cat][finding.severity]++
      })
      return acc
    }, {})

    const mitreTechniques = findings.reduce((acc: any, finding: any) => {
      const techniques = finding.mitre_techniques || []
      techniques.forEach((tech: string) => {
        if (!acc[tech]) {
          acc[tech] = { name: tech, findings: [], critical: 0, high: 0, medium: 0, low: 0 }
        }
        acc[tech].findings.push(finding)
        acc[tech][finding.severity]++
      })
      return acc
    }, {})

    const nistFunctions = analysis?.compliance_gaps?.filter((gap: any) => gap.function) || []
    const cisControls = analysis?.compliance_gaps?.filter((gap: any) => gap.control_id) || []

    return {
      owasp: Object.values(owaspCategories),
      mitre: Object.values(mitreTechniques),
      nist: nistFunctions,
      cis: cisControls,
    }
  }

  const frameworkData = extractFrameworkData()

  const renderFrameworkSection = (framework: string, title: string, data: any[]) => {
    const isExpanded = expandedFrameworks.has(framework)
    const totalFindings = data.reduce(
      (sum, item) => sum + (item.findings?.length || 1),
      0
    )
    const criticalCount = data.reduce((sum, item) => sum + (item.critical || 0), 0)

    return (
      <div className="panel">
        <button
          type="button"
          onClick={() => toggleFramework(framework)}
          className="w-full text-left panel-header hover:bg-panel transition-colors"
        >
          <div className="flex items-center gap-2 normal-case tracking-normal">
            {isExpanded ? (
              <ChevronDownIcon className="h-3.5 w-3.5 text-fg-subtle" />
            ) : (
              <ChevronRightIcon className="h-3.5 w-3.5 text-fg-subtle" />
            )}
            {getFrameworkIcon(framework)}
            <h3 className="text-xs font-semibold text-fg uppercase tracking-wider">{title}</h3>
            <span className="badge badge-neutral">{data.length} categories</span>
          </div>
          <div className="flex items-center gap-3 text-2xs normal-case tracking-normal">
            <span className="text-fg-muted tabular-nums">{totalFindings} findings</span>
            {criticalCount > 0 && (
              <span className="badge badge-crit">{criticalCount} critical</span>
            )}
          </div>
        </button>

        {isExpanded && (
          <div className="p-4 space-y-2">
            {data.map((item, index) => (
              <div key={index} className="rounded border border-border bg-panel-2 p-3">
                <div className="flex items-center justify-between mb-1.5 gap-2 flex-wrap">
                  <h4 className="text-sm font-medium text-fg">
                    {item.name || item.title || `Category ${index + 1}`}
                  </h4>
                  <div className="flex gap-1.5">
                    {item.critical > 0 && (
                      <span className="badge badge-crit">{item.critical} critical</span>
                    )}
                    {item.high > 0 && <span className="badge badge-bad">{item.high} high</span>}
                  </div>
                </div>

                {item.findings && item.findings.length > 0 && (
                  <ul className="space-y-0.5 text-xs text-fg-muted">
                    {item.findings.slice(0, 3).map((finding: any, fIndex: number) => (
                      <li key={fIndex} className="truncate">
                        • {finding.title}
                      </li>
                    ))}
                    {item.findings.length > 3 && (
                      <li className="text-fg-subtle">
                        … and {item.findings.length - 3} more
                      </li>
                    )}
                  </ul>
                )}

                {item.description && (
                  <p className="text-xs text-fg-muted mt-2">{item.description}</p>
                )}

                {item.compliance_status && (
                  <div className="mt-2">
                    <span
                      className={`badge ${
                        item.compliance_status === 'compliant'
                          ? 'badge-ok'
                          : item.compliance_status === 'partial'
                          ? 'badge-warn'
                          : 'badge-bad'
                      }`}
                    >
                      {item.compliance_status.toUpperCase()}
                    </span>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    )
  }

  const StatTile = ({
    icon,
    label,
    value,
    sublabel,
  }: {
    icon: React.ReactNode
    label: string
    value: number
    sublabel: string
  }) => (
    <div className="kpi">
      <div className="flex items-center gap-1.5">
        {icon}
        <span className="kpi-label !text-fg-muted !normal-case !tracking-normal">{label}</span>
      </div>
      <div className="kpi-value">{value}</div>
      <div className="text-2xs text-fg-subtle uppercase tracking-wider">{sublabel}</div>
    </div>
  )

  return (
    <div className="space-y-4">
      <div className="panel">
        <div className="panel-header">
          <span className="flex items-center gap-2">
            <ShieldCheckIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
            Security framework analysis
          </span>
        </div>

        <div className="p-4 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
            <StatTile
              icon={<ShieldCheckIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--accent))' }} />}
              label="OWASP 2025"
              value={frameworkData.owasp.length}
              sublabel="Categories"
            />
            <StatTile
              icon={
                <ExclamationTriangleIcon
                  className="h-3.5 w-3.5"
                  style={{ color: 'rgb(var(--bad))' }}
                />
              }
              label="MITRE ATT&CK"
              value={frameworkData.mitre.length}
              sublabel="Techniques"
            />
            <StatTile
              icon={<CheckCircleIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--accent))' }} />}
              label="NIST CSF"
              value={frameworkData.nist.length}
              sublabel="Gaps"
            />
            <StatTile
              icon={
                <InformationCircleIcon
                  className="h-3.5 w-3.5"
                  style={{ color: 'rgb(var(--ok))' }}
                />
              }
              label="CIS controls"
              value={frameworkData.cis.length}
              sublabel="Controls"
            />
          </div>

          <div className="space-y-3">
            {frameworkData.owasp.length > 0 &&
              renderFrameworkSection('owasp', 'OWASP Top 10 2025', frameworkData.owasp)}
            {frameworkData.mitre.length > 0 &&
              renderFrameworkSection('mitre', 'MITRE ATT&CK framework', frameworkData.mitre)}
            {frameworkData.nist.length > 0 &&
              renderFrameworkSection('nist', 'NIST cybersecurity framework', frameworkData.nist)}
            {frameworkData.cis.length > 0 &&
              renderFrameworkSection('cis', 'CIS controls', frameworkData.cis)}
          </div>
        </div>
      </div>
    </div>
  )
}
