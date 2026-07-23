'use client'

import React, { useState } from 'react'
import {
  ServerIcon,
  ShieldCheckIcon,
  ArrowPathIcon,
  ExclamationTriangleIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  GlobeAltIcon,
  CircleStackIcon,
  CogIcon,
  LockClosedIcon,
} from '@heroicons/react/24/outline'

interface ArchitectureVisualizationProps {
  analysis: any
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
}

function securityBadge(level: string) {
  switch (level) {
    case 'public':
      return 'badge-ok'
    case 'internal':
      return 'badge-accent'
    case 'confidential':
      return 'badge-bad'
    case 'restricted':
      return 'badge-crit'
    default:
      return 'badge-neutral'
  }
}

function exposureBadge(level: string) {
  switch (level) {
    case 'external':
      return 'badge-bad'
    case 'internal':
      return 'badge-warn'
    case 'isolated':
      return 'badge-ok'
    default:
      return 'badge-neutral'
  }
}

function flowIcon(componentType: string) {
  switch (componentType.toLowerCase()) {
    case 'frontend':
    case 'user':
      return <GlobeAltIcon className="h-4 w-4" style={{ color: 'rgb(var(--accent))' }} />
    case 'backend':
    case 'api gateway':
      return <ServerIcon className="h-4 w-4" style={{ color: 'rgb(var(--ok))' }} />
    case 'database':
      return <CircleStackIcon className="h-4 w-4" style={{ color: 'rgb(var(--accent))' }} />
    default:
      return <CogIcon className="h-4 w-4 text-fg-subtle" />
  }
}

export default function ArchitectureVisualization({ analysis }: ArchitectureVisualizationProps) {
  const [expandedSections, setExpandedSections] = useState<Set<string>>(new Set(['dataflows']))

  const toggleSection = (section: string) => {
    const next = new Set(expandedSections)
    if (next.has(section)) next.delete(section)
    else next.add(section)
    setExpandedSections(next)
  }

  const architectureAnalysis = analysis?.architecture_analysis
  const components = analysis?.components || []

  const extract = () => {
    if (architectureAnalysis) {
      return {
        dataFlows: architectureAnalysis.data_flows || [],
        trustBoundaries: architectureAnalysis.trust_boundaries || [],
        attackSurfaces: architectureAnalysis.attack_surfaces || [],
        architectureAssessment: architectureAnalysis.architecture_assessment || {},
      }
    }

    const dataFlows: any[] = []
    const trustBoundaries: any[] = []
    const attackSurfaces: any[] = []

    components.forEach((component: any, index: number) => {
      const compName = component.name || `Component ${index + 1}`
      const compType = component.type || 'unknown'

      if (compType === 'frontend') {
        dataFlows.push({
          from: compName,
          to: 'API Gateway',
          data_type: 'user_requests',
          security_level: 'public',
          encryption_required: true,
          authentication_required: true,
        })
      } else if (compType === 'backend') {
        dataFlows.push({
          from: 'API Gateway',
          to: compName,
          data_type: 'api_requests',
          security_level: 'internal',
          encryption_required: true,
          authentication_required: true,
        })
      } else if (compType === 'database') {
        dataFlows.push({
          from: 'Backend Services',
          to: compName,
          data_type: 'application_data',
          security_level: 'confidential',
          encryption_required: true,
          authentication_required: true,
        })
      }

      if (['frontend', 'api'].includes(compType)) {
        trustBoundaries.push({
          name: `${compType}_boundary`,
          components: [compName],
          security_controls: ['authentication', 'authorization'],
          gaps: [],
        })
      }

      if (['frontend', 'api', 'backend'].includes(compType)) {
        attackSurfaces.push({
          name: `${compName}_surface`,
          components: [compName],
          exposure_level: compType === 'frontend' ? 'external' : 'internal',
          potential_threats: ['injection', 'authentication_bypass', 'data_exfiltration'],
        })
      }
    })

    return {
      dataFlows,
      trustBoundaries,
      attackSurfaces,
      architectureAssessment: {
        strengths: [`Identified ${components.length} system components`],
        weaknesses: ['Complex data flows require security controls'],
        recommendations: ['Implement zero-trust architecture', 'Add API security'],
      },
    }
  }

  const architectureData = extract()

  const renderDataFlow = (flow: any, index: number) => (
    <div key={index} className="panel p-3 space-y-2">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          {flowIcon(flow.from)}
          <ArrowPathIcon className="h-3.5 w-3.5 text-fg-subtle" />
          {flowIcon(flow.to)}
        </div>
        <span className={`badge ${securityBadge(flow.security_level)}`}>
          {flow.security_level}
        </span>
      </div>

      <div>
        <div className="text-sm font-medium text-fg">
          {flow.from} → {flow.to}
        </div>
        <div className="text-xs text-fg-muted mt-0.5">Data type: {flow.data_type}</div>
        <div className="flex items-center gap-3 mt-2 text-2xs text-fg-muted">
          {flow.encryption_required && (
            <span className="inline-flex items-center gap-1">
              <LockClosedIcon className="h-3 w-3" style={{ color: 'rgb(var(--ok))' }} />
              Encrypted
            </span>
          )}
          {flow.authentication_required && (
            <span className="inline-flex items-center gap-1">
              <ShieldCheckIcon className="h-3 w-3" style={{ color: 'rgb(var(--accent))' }} />
              Auth required
            </span>
          )}
        </div>
      </div>
    </div>
  )

  const renderTrustBoundary = (boundary: any, index: number) => (
    <div key={index} className="panel p-3 space-y-2">
      <div className="flex items-center justify-between">
        <h4 className="text-sm font-medium text-fg">{boundary.name}</h4>
        <ShieldCheckIcon className="h-4 w-4" style={{ color: 'rgb(var(--accent))' }} />
      </div>

      <div>
        <div className="text-2xs text-fg-subtle uppercase tracking-wider mb-1">Components</div>
        <div className="flex flex-wrap gap-1">
          {boundary.components.map((comp: string, i: number) => (
            <span key={i} className="badge badge-neutral">
              {comp}
            </span>
          ))}
        </div>
      </div>

      <div>
        <div className="text-2xs text-fg-subtle uppercase tracking-wider mb-1">
          Security controls
        </div>
        <div className="flex flex-wrap gap-1">
          {boundary.security_controls.map((control: string, i: number) => (
            <span key={i} className="badge badge-ok">
              {control}
            </span>
          ))}
        </div>
      </div>

      {boundary.gaps && boundary.gaps.length > 0 && (
        <div>
          <div className="text-2xs uppercase tracking-wider mb-1" style={{ color: 'rgb(var(--bad))' }}>
            Security gaps
          </div>
          <ul className="space-y-0.5">
            {boundary.gaps.map((gap: string, i: number) => (
              <li key={i} className="text-xs" style={{ color: 'rgb(var(--bad))' }}>
                • {gap}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )

  const renderAttackSurface = (surface: any, index: number) => (
    <div key={index} className="panel p-3 space-y-2">
      <div className="flex items-center justify-between">
        <h4 className="text-sm font-medium text-fg">{surface.name}</h4>
        <span className={`badge ${exposureBadge(surface.exposure_level)}`}>
          {surface.exposure_level}
        </span>
      </div>

      <div>
        <div className="text-2xs text-fg-subtle uppercase tracking-wider mb-1">Components</div>
        <div className="flex flex-wrap gap-1">
          {surface.components.map((comp: string, i: number) => (
            <span key={i} className="badge badge-neutral">
              {comp}
            </span>
          ))}
        </div>
      </div>

      <div>
        <div className="text-2xs text-fg-subtle uppercase tracking-wider mb-1">
          Potential threats
        </div>
        <div className="flex flex-wrap gap-1">
          {surface.potential_threats.map((threat: string, i: number) => (
            <span key={i} className="badge badge-bad">
              {threat}
            </span>
          ))}
        </div>
      </div>
    </div>
  )

  const Section = ({
    id,
    title,
    count,
    countLabel,
    children,
  }: {
    id: string
    title: string
    count: number
    countLabel: string
    children: React.ReactNode
  }) => {
    const isExpanded = expandedSections.has(id)
    return (
      <div>
        <button
          type="button"
          onClick={() => toggleSection(id)}
          className="w-full flex items-center justify-between p-2 rounded hover:bg-panel-2 transition-colors"
        >
          <div className="flex items-center gap-2">
            {isExpanded ? (
              <ChevronDownIcon className="h-3.5 w-3.5 text-fg-subtle" />
            ) : (
              <ChevronRightIcon className="h-3.5 w-3.5 text-fg-subtle" />
            )}
            <h3 className="text-sm font-semibold text-fg">{title}</h3>
          </div>
          <span className="badge badge-neutral">
            {count} {countLabel}
          </span>
        </button>

        {isExpanded && <div className="mt-2">{children}</div>}
      </div>
    )
  }

  return (
    <div className="panel">
      <div className="panel-header">
        <span className="flex items-center gap-2">
          <ServerIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
          Architecture analysis
        </span>
      </div>

      <div className="p-4 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div className="kpi">
            <div className="flex items-center justify-between">
              <span className="kpi-label">Data flows</span>
              <ArrowPathIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--accent))' }} />
            </div>
            <div className="kpi-value">{architectureData.dataFlows.length}</div>
            <div className="text-2xs text-fg-subtle">Identified connections</div>
          </div>
          <div className="kpi">
            <div className="flex items-center justify-between">
              <span className="kpi-label">Trust boundaries</span>
              <ShieldCheckIcon className="h-3.5 w-3.5" style={{ color: 'rgb(var(--ok))' }} />
            </div>
            <div className="kpi-value">{architectureData.trustBoundaries.length}</div>
            <div className="text-2xs text-fg-subtle">Security zones</div>
          </div>
          <div className="kpi">
            <div className="flex items-center justify-between">
              <span className="kpi-label">Attack surfaces</span>
              <ExclamationTriangleIcon
                className="h-3.5 w-3.5"
                style={{ color: 'rgb(var(--bad))' }}
              />
            </div>
            <div className="kpi-value">{architectureData.attackSurfaces.length}</div>
            <div className="text-2xs text-fg-subtle">Potential entry points</div>
          </div>
        </div>

        <Section
          id="dataflows"
          title="Data flows"
          count={architectureData.dataFlows.length}
          countLabel="flows"
        >
          <div className="space-y-2">
            {architectureData.dataFlows.map((flow: any, index: number) =>
              renderDataFlow(flow, index)
            )}
          </div>
        </Section>

        <Section
          id="trustboundaries"
          title="Trust boundaries"
          count={architectureData.trustBoundaries.length}
          countLabel="boundaries"
        >
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {architectureData.trustBoundaries.map((boundary: any, index: number) =>
              renderTrustBoundary(boundary, index)
            )}
          </div>
        </Section>

        <Section
          id="attacksurfaces"
          title="Attack surfaces"
          count={architectureData.attackSurfaces.length}
          countLabel="surfaces"
        >
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {architectureData.attackSurfaces.map((surface: any, index: number) =>
              renderAttackSurface(surface, index)
            )}
          </div>
        </Section>

        <div className="panel">
          <div className="panel-header">
            <span>Architecture assessment</span>
          </div>
          <div className="p-4 grid grid-cols-1 md:grid-cols-3 gap-3">
            <div>
              <h4
                className="text-2xs font-semibold uppercase tracking-wider mb-1.5"
                style={{ color: 'rgb(var(--ok))' }}
              >
                Strengths
              </h4>
              <ul className="space-y-1 text-xs text-fg-muted">
                {architectureData.architectureAssessment.strengths?.map(
                  (strength: string, index: number) => (
                    <li key={index}>• {strength}</li>
                  )
                )}
              </ul>
            </div>

            <div>
              <h4
                className="text-2xs font-semibold uppercase tracking-wider mb-1.5"
                style={{ color: 'rgb(var(--warn))' }}
              >
                Areas for improvement
              </h4>
              <ul className="space-y-1 text-xs text-fg-muted">
                {architectureData.architectureAssessment.weaknesses?.map(
                  (weakness: string, index: number) => (
                    <li key={index}>• {weakness}</li>
                  )
                )}
              </ul>
            </div>

            <div>
              <h4
                className="text-2xs font-semibold uppercase tracking-wider mb-1.5"
                style={{ color: 'rgb(var(--accent))' }}
              >
                Recommendations
              </h4>
              <ul className="space-y-1 text-xs text-fg-muted">
                {architectureData.architectureAssessment.recommendations?.map(
                  (rec: string, index: number) => (
                    <li key={index}>• {rec}</li>
                  )
                )}
              </ul>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
