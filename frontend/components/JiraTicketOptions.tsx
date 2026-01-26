'use client'

import { useState } from 'react'
import { 
  TicketIcon, 
  CheckCircleIcon,
  ExclamationTriangleIcon,
  ClipboardDocumentIcon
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

export default function JiraTicketOptions({ analysis, onTicketsCreated }: JiraTicketOptionsProps) {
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
    low: 'Low'
  })
  const [assignee, setAssignee] = useState('')
  const [labels, setLabels] = useState('security, automated-analysis')

  const loadProjects = async () => {
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/integrations/jira-projects`)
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
      setCreateMessage('Please select a project and at least one finding')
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
        labels: labels.split(',').map(l => l.trim()).filter(l => l) || undefined
      }

      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/integrations/create-jira-tickets`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(ticketRequest),
      })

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
      setCreateMessage(error instanceof Error ? error.message : 'Ticket creation failed')
    } finally {
      setIsCreating(false)
    }
  }

  const toggleFinding = (findingId: string) => {
    setSelectedFindings(prev => 
      prev.includes(findingId)
        ? prev.filter(id => id !== findingId)
        : [...prev, findingId]
    )
  }

  const selectAllFindings = () => {
    setSelectedFindings(analysis.findings.map(f => f.id))
  }

  const clearSelection = () => {
    setSelectedFindings([])
  }

  // Load projects on component mount
  useState(() => {
    loadProjects()
  })

  return (
    <div className="max-w-2xl mx-auto">
      <div className="text-left mb-8">
        <h3 className="text-xl font-bold text-gray-900 mb-2">Create Jira Tickets</h3>
        <p className="text-gray-600">
          Create Jira tickets for security findings to track remediation efforts.
        </p>
      </div>

      {/* Create Status */}
      {createStatus !== 'idle' && (
        <div className={`mb-6 rounded-lg p-4 ${
          createStatus === 'success' 
            ? 'bg-green-50 border border-green-200' 
            : 'bg-red-50 border border-red-200'
        }`}>
          <div className="flex items-center">
            {createStatus === 'success' ? (
              <CheckCircleIcon className="h-5 w-5 text-green-400 mr-2" />
            ) : (
              <ExclamationTriangleIcon className="h-5 w-5 text-red-400 mr-2" />
            )}
            <span className={`text-sm ${
              createStatus === 'success' ? 'text-green-800' : 'text-red-800'
            }`}>
              {createMessage}
            </span>
          </div>
        </div>
      )}

      {/* Project Selection */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Jira Project
        </label>
        <select
          value={selectedProject}
          onChange={(e) => setSelectedProject(e.target.value)}
          className="input w-full"
        >
          <option value="">Select a project...</option>
          {projects.map((project) => (
            <option key={project.key} value={project.key}>
              {project.name} ({project.key})
            </option>
          ))}
        </select>
        {projects.length === 0 && (
          <p className="text-sm text-gray-500 mt-1">
            No Jira projects available. Please configure the integration first.
          </p>
        )}
      </div>

      {/* Findings Selection */}
      <div className="mb-6">
        <div className="flex items-center justify-between mb-2">
          <label className="block text-sm font-medium text-gray-700">
            Security Findings ({selectedFindings.length} selected)
          </label>
          <div className="flex space-x-2">
            <button
              onClick={selectAllFindings}
              className="text-xs text-primary-600 hover:text-primary-700"
            >
              Select All
            </button>
            <button
              onClick={clearSelection}
              className="text-xs text-gray-600 hover:text-gray-700"
            >
              Clear
            </button>
          </div>
        </div>
        
        <div className="space-y-2 max-h-48 overflow-y-auto border border-gray-200 rounded-lg p-3">
          {analysis.findings.map((finding) => (
            <label key={finding.id} className="flex items-start cursor-pointer p-2 hover:bg-gray-50 rounded">
              <input
                type="checkbox"
                checked={selectedFindings.includes(finding.id)}
                onChange={() => toggleFinding(finding.id)}
                className="h-4 w-4 text-primary-600 focus:ring-primary-500 border-gray-300 rounded mr-3 mt-1"
              />
              <div className="flex-1">
                <div className="flex items-center space-x-2">
                  <span className="text-sm font-medium">{finding.title}</span>
                  <span className={`px-2 py-1 text-xs rounded ${
                    finding.severity === 'critical' ? 'bg-red-100 text-red-800' :
                    finding.severity === 'high' ? 'bg-orange-100 text-orange-800' :
                    finding.severity === 'medium' ? 'bg-yellow-100 text-yellow-800' :
                    'bg-green-100 text-green-800'
                  }`}>
                    {finding.severity.toUpperCase()}
                  </span>
                </div>
                <p className="text-xs text-gray-600 mt-1">{finding.description}</p>
              </div>
            </label>
          ))}
        </div>
      </div>

      {/* Priority Mapping */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Priority Mapping
        </label>
        <div className="grid grid-cols-2 gap-3">
          {Object.entries(priorityMapping).map(([severity, priority]) => (
            <div key={severity} className="flex items-center space-x-2">
              <span className="text-sm text-gray-600 capitalize">{severity}:</span>
              <select
                value={priority}
                onChange={(e) => setPriorityMapping(prev => ({
                  ...prev,
                  [severity]: e.target.value
                }))}
                className="text-sm input"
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

      {/* Additional Options */}
      <div className="mb-6 grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Assignee (Optional)
          </label>
          <input
            type="text"
            value={assignee}
            onChange={(e) => setAssignee(e.target.value)}
            className="input w-full"
            placeholder="Username or email..."
          />
        </div>
        
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Labels (comma-separated)
          </label>
          <input
            type="text"
            value={labels}
            onChange={(e) => setLabels(e.target.value)}
            className="input w-full"
            placeholder="security, automated-analysis..."
          />
        </div>
      </div>

      {/* Create Button */}
      <div className="flex justify-center">
        <button
          onClick={handleCreateTickets}
          disabled={isCreating || !selectedProject || selectedFindings.length === 0}
          className="btn btn-primary flex items-center"
        >
          {isCreating ? (
            <>
              <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white mr-2"></div>
              Creating Tickets...
            </>
          ) : (
            <>
              <TicketIcon className="h-4 w-4 mr-2" />
              Create {selectedFindings.length} Jira Ticket{selectedFindings.length !== 1 ? 's' : ''}
            </>
          )}
        </button>
      </div>

      {/* Analysis Summary */}
      <div className="mt-8 p-4 bg-gray-50 rounded-lg">
        <h4 className="text-sm font-medium text-gray-700 mb-2">Analysis Summary</h4>
        <div className="text-xs text-gray-600 space-y-1">
          <div>• {analysis.findings.length} total findings in analysis</div>
          <div>• {analysis.findings.filter(f => f.severity === 'critical').length} critical findings</div>
          <div>• {analysis.findings.filter(f => f.severity === 'high').length} high findings</div>
          <div>• Confidence score: {(analysis.confidence_score * 100).toFixed(1)}%</div>
        </div>
      </div>

      {/* Jira Info */}
      <div className="mt-6 p-4 bg-blue-50 rounded-lg">
        <div className="flex items-start">
          <TicketIcon className="h-5 w-5 text-blue-400 mr-2 mt-0.5" />
          <div>
            <h4 className="text-sm font-medium text-blue-900 mb-1">About Jira Integration</h4>
            <p className="text-sm text-blue-700">
              This will create Jira tickets with detailed security findings, including descriptions, 
              recommendations, and analysis context. Tickets will be automatically assigned priorities 
              based on finding severity and tagged for easy tracking.
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
