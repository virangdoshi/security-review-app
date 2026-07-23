'use client'

import { useEffect, useState } from 'react'
import {
  TicketIcon,
  CheckCircleIcon,
  ExclamationTriangleIcon,
} from '@heroicons/react/24/outline'
import { Analysis } from '@/types'

interface JiraTicketOptionsProps {
  analysis: Analysis
  onTicketsCreated?: (tickets: any[]) => void
}

interface JiraProject {
  key: string
  name: string
  projectTypeKey: string
  lead: string
  description: string
}

function severityBadge(severity: string) {
  switch (severity.toLowerCase()) {
    case 'critical':
      return 'badge-crit'
    case 'high':
      return 'badge-bad'
    case 'medium':
      return 'badge-warn'
    case 'low':
      return 'badge-ok'
    default:
      return 'badge-neutral'
  }
}

export default function JiraTicketOptions({
  analysis,
  onTicketsCreated,
}: JiraTicketOptionsProps) {
  const [isCreating, setIsCreating] = useState(false)
  const [createStatus, setCreateStatus] = useState<'idle' | 'success' | 'error'>('idle')
  const [createMessage, setCreateMessage] = useState('')
  const [projects, setProjects] = useState<JiraProject[]>([])
  const [selectedProject, setSelectedProject] = useState('')
  const [selectedFindings, setSelectedFindings] = useState<string[]>([])
  const [priorityMapping, setPriorityMapping] = useState({
    critical: 'Highest',
    high: 'High',
    medium: 'Medium',
    low: 'Low',
  })
  const [assignee, setAssignee] = useState('')
  const [labels, setLabels] = useState('security, automated-analysis')

  const loadProjects = async () => {
    try {
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/jira/jira-projects`
      )
      if (response.ok) {
        const data = await response.json()
        setProjects(data.projects || [])
      }
    } catch (error) {
      console.error('Failed to load Jira projects:', error)
      setProjects([])
    }
  }

  const handleCreateTickets = async () => {
    if (!selectedProject || selectedFindings.length === 0) {
      setCreateStatus('error')
      setCreateMessage('Please select a project and at least one finding.')
      return
    }

    setIsCreating(true)
    setCreateStatus('idle')
    setCreateMessage('')

    try {
      const ticketRequest = {
        analysis_id: analysis.analysis_id,
        project_key: selectedProject,
        findings: selectedFindings,
        priority_mapping: priorityMapping,
        assignee: assignee || undefined,
        labels:
          labels
            .split(',')
            .map((l) => l.trim())
            .filter((l) => l) || undefined,
      }

      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/jira/create-jira-tickets`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(ticketRequest),
        }
      )

      if (!response.ok) {
        throw new Error(`Ticket creation failed: ${response.statusText}`)
      }

      const result = await response.json()

      setCreateStatus('success')
      setCreateMessage(result.message)

      if (result.tickets_created.length > 0 && onTicketsCreated) {
        onTicketsCreated(result.tickets_created)
      }
    } catch (error) {
      setCreateStatus('error')
      setCreateMessage(
        error instanceof Error ? error.message : 'Ticket creation failed'
      )
    } finally {
      setIsCreating(false)
    }
  }

  const toggleFinding = (findingId: string) => {
    setSelectedFindings((prev) =>
      prev.includes(findingId)
        ? prev.filter((id) => id !== findingId)
        : [...prev, findingId]
    )
  }

  const selectAllFindings = () => {
    setSelectedFindings(analysis.findings.map((f) => f.id))
  }

  const clearSelection = () => {
    setSelectedFindings([])
  }

  useEffect(() => {
    loadProjects()
  }, [])

  return (
    <div className="panel max-w-2xl mx-auto">
      <div className="panel-header">
        <span className="flex items-center gap-2">
          <TicketIcon className="w-4 h-4" style={{ color: 'rgb(var(--accent))' }} />
          Create Jira tickets
        </span>
      </div>
      <div className="p-4 space-y-4">
        <p className="text-xs text-fg-muted">
          Create Jira tickets for security findings to track remediation efforts.
        </p>

        {createStatus !== 'idle' && (
          <div
            className="panel p-3 text-xs flex items-center gap-2"
            style={
              createStatus === 'success'
                ? {
                    borderColor: 'rgb(var(--ok) / 0.4)',
                    background: 'rgb(var(--ok) / 0.05)',
                    color: 'rgb(var(--ok))',
                  }
                : {
                    borderColor: 'rgb(var(--bad) / 0.4)',
                    background: 'rgb(var(--bad) / 0.05)',
                    color: 'rgb(var(--bad))',
                  }
            }
          >
            {createStatus === 'success' ? (
              <CheckCircleIcon className="h-4 w-4 flex-shrink-0" />
            ) : (
              <ExclamationTriangleIcon className="h-4 w-4 flex-shrink-0" />
            )}
            <span>{createMessage}</span>
          </div>
        )}

        <div>
          <label className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
            Jira project
          </label>
          <select
            value={selectedProject}
            onChange={(e) => setSelectedProject(e.target.value)}
            className="input mt-1.5"
          >
            <option value="">Select a project…</option>
            {projects.map((project) => (
              <option key={project.key} value={project.key}>
                {project.name} ({project.key})
              </option>
            ))}
          </select>
          {projects.length === 0 && (
            <p className="text-2xs text-fg-subtle mt-1">
              No Jira projects available. Please configure the integration first.
            </p>
          )}
        </div>

        <div>
          <div className="flex items-center justify-between">
            <label className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
              Security findings ({selectedFindings.length} selected)
            </label>
            <div className="flex items-center gap-2">
              <button
                onClick={selectAllFindings}
                className="text-2xs hover:underline"
                style={{ color: 'rgb(var(--accent))' }}
              >
                Select all
              </button>
              <span className="text-fg-subtle">·</span>
              <button
                onClick={clearSelection}
                className="text-2xs text-fg-muted hover:text-fg"
              >
                Clear
              </button>
            </div>
          </div>

          <div className="panel mt-1.5 max-h-56 overflow-y-auto divide-y divide-border">
            {analysis.findings.map((finding) => {
              const checked = selectedFindings.includes(finding.id)
              return (
                <label
                  key={finding.id}
                  className="flex items-start gap-2 cursor-pointer p-2.5 hover:bg-panel-2"
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleFinding(finding.id)}
                    className="h-3.5 w-3.5 rounded border-border mt-0.5"
                    style={{ accentColor: 'rgb(var(--accent))' }}
                  />
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="text-xs font-medium text-fg">
                        {finding.title}
                      </span>
                      <span className={`badge ${severityBadge(finding.severity)}`}>
                        {finding.severity.toUpperCase()}
                      </span>
                    </div>
                    <p className="text-2xs text-fg-muted mt-0.5 line-clamp-2">
                      {finding.description}
                    </p>
                  </div>
                </label>
              )
            })}
          </div>
        </div>

        <div>
          <label className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
            Priority mapping
          </label>
          <div className="grid grid-cols-2 gap-2 mt-1.5">
            {Object.entries(priorityMapping).map(([severity, priority]) => (
              <div key={severity} className="flex items-center gap-2">
                <span className="text-2xs text-fg-muted capitalize w-16">
                  {severity}:
                </span>
                <select
                  value={priority}
                  onChange={(e) =>
                    setPriorityMapping((prev) => ({
                      ...prev,
                      [severity]: e.target.value,
                    }))
                  }
                  className="input flex-1"
                >
                  <option value="Highest">Highest</option>
                  <option value="High">High</option>
                  <option value="Medium">Medium</option>
                  <option value="Low">Low</option>
                  <option value="Lowest">Lowest</option>
                </select>
              </div>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div>
            <label className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
              Assignee (optional)
            </label>
            <input
              type="text"
              value={assignee}
              onChange={(e) => setAssignee(e.target.value)}
              className="input mt-1.5"
              placeholder="Username or email…"
            />
          </div>
          <div>
            <label className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle">
              Labels (comma-separated)
            </label>
            <input
              type="text"
              value={labels}
              onChange={(e) => setLabels(e.target.value)}
              className="input mt-1.5 font-mono"
              placeholder="security, automated-analysis…"
            />
          </div>
        </div>

        <div className="flex justify-end pt-2 border-t border-border">
          <button
            onClick={handleCreateTickets}
            disabled={
              isCreating || !selectedProject || selectedFindings.length === 0
            }
            className="btn btn-primary disabled:opacity-50"
          >
            {isCreating ? (
              <>
                <div className="animate-spin rounded-full h-3.5 w-3.5 border-2 border-white/30 border-t-white" />
                Creating…
              </>
            ) : (
              <>
                <TicketIcon className="h-3.5 w-3.5" />
                Create {selectedFindings.length} ticket
                {selectedFindings.length !== 1 ? 's' : ''}
              </>
            )}
          </button>
        </div>

        <div className="panel p-3 bg-panel-2">
          <h4 className="text-2xs font-semibold uppercase tracking-wider text-fg-subtle mb-1.5">
            Analysis summary
          </h4>
          <ul className="text-xs text-fg-muted space-y-0.5">
            <li>
              <span className="font-mono tabular-nums text-fg">
                {analysis.findings.length}
              </span>{' '}
              total findings in analysis
            </li>
            <li>
              <span
                className="font-mono tabular-nums"
                style={{ color: 'rgb(var(--crit))' }}
              >
                {analysis.findings.filter((f) => f.severity === 'critical').length}
              </span>{' '}
              critical findings
            </li>
            <li>
              <span
                className="font-mono tabular-nums"
                style={{ color: 'rgb(var(--bad))' }}
              >
                {analysis.findings.filter((f) => f.severity === 'high').length}
              </span>{' '}
              high findings
            </li>
            <li>
              Confidence score:{' '}
              <span className="font-mono tabular-nums text-fg">
                {(analysis.confidence_score * 100).toFixed(1)}%
              </span>
            </li>
          </ul>
        </div>

        <div
          className="panel p-3 text-xs flex items-start gap-2"
          style={{
            borderColor: 'rgb(var(--accent) / 0.4)',
            background: 'rgb(var(--accent) / 0.05)',
          }}
        >
          <TicketIcon
            className="h-4 w-4 flex-shrink-0 mt-0.5"
            style={{ color: 'rgb(var(--accent))' }}
          />
          <div>
            <h4 className="font-semibold text-fg mb-0.5">About Jira integration</h4>
            <p className="text-fg-muted">
              This will create Jira tickets with detailed security findings, including
              descriptions, recommendations, and analysis context. Tickets will be
              automatically assigned priorities based on finding severity and tagged
              for easy tracking.
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
