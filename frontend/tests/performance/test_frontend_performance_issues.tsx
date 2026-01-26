/**
 * Test to demonstrate frontend performance anti-patterns.
 * 
 * This test shows performance issues in React components:
 * 1. Excessive useState hooks causing unnecessary re-renders
 * 2. Missing dependency arrays causing infinite loops
 * 3. Inefficient filtering/sorting operations
 * 4. Missing memoization for expensive calculations
 */

import React, { useState, useEffect, useCallback, memo } from 'react'

// Mock data for testing
interface Analysis {
  id: string
  document_title: string
  timestamp: string
  findings: { priority: string; severity: string }[]
  confidence_score: number
}

const generateMockAnalyses = (count: number): Analysis[] => 
  Array.from({ length: count }, (_, i) => ({
    id: `analysis-${i}`,
    document_title: `Document ${i}`,
    timestamp: new Date(Date.now() - i * 1000 * 60 * 60).toISOString(),
    findings: Array.from({ length: Math.floor(Math.random() * 10) + 1 }, (_, j) => ({
      priority: ['P0', 'P1', 'P2', 'P3'][Math.floor(Math.random() * 4)],
      severity: ['critical', 'high', 'medium', 'low'][Math.floor(Math.random() * 4)]
    })),
    confidence_score: Math.random()
  }))

// Performance monitoring utilities
class PerformanceMonitor {
  private renders: number = 0
  private startTime: number = Date.now()
  
  logRender(componentName: string) {
    this.renders++
    const elapsed = Date.now() - this.startTime
    console.log(`🔄 ${componentName} render #${this.renders} (${elapsed}ms elapsed)`)
  }
  
  getStats() {
    return {
      renders: this.renders,
      elapsed: Date.now() - this.startTime,
      rendersPerSecond: this.renders / ((Date.now() - this.startTime) / 1000)
    }
  }
  
  reset() {
    this.renders = 0
    this.startTime = Date.now()
  }
}

const perfMonitor = new PerformanceMonitor()

// ANTI-PATTERN 1: Excessive useState hooks
const ProblematicComponent = () => {
  const [analyses, setAnalyses] = useState<Analysis[]>(generateMockAnalyses(100))
  const [filteredAnalyses, setFilteredAnalyses] = useState<Analysis[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [filterPriority, setFilterPriority] = useState('all')
  const [sortBy, setSortBy] = useState<'date' | 'findings' | 'confidence'>('date')
  const [currentPage, setCurrentPage] = useState(1)
  const [pageSize] = useState(12)
  const [stats, setStats] = useState({}) // This will be recalculated on every render!
  
  perfMonitor.logRender('ProblematicComponent')
  
  // ANTI-PATTERN 2: Expensive calculations on every render
  const expensiveStats = {
    total: analyses.length,
    critical: analyses.filter(a => a.findings?.[0]?.priority === 'P0').length,
    high: analyses.filter(a => a.findings?.[0]?.priority === 'P1').length,
    avgConfidence: analyses.length > 0 
      ? Math.round(analyses.reduce((sum, a) => sum + a.confidence_score, 0) / analyses.length * 100)
      : 0
  }
  
  // ANTI-PATTERN 3: Missing dependency array or wrong dependencies
  useEffect(() => {
    // This runs on EVERY render because no dependency array
    console.log('🔄 Expensive filtering running on every render')
    
    let filtered = [...analyses]
    
    if (searchQuery) {
      const query = searchQuery.toLowerCase()
      filtered = filtered.filter(analysis => 
        (analysis.document_title || '').toLowerCase().includes(query)
      )
    }
    
    if (filterPriority !== 'all') {
      filtered = filtered.filter(analysis => 
        analysis.findings?.[0]?.priority === filterPriority
      )
    }
    
    filtered.sort((a, b) => {
      switch (sortBy) {
        case 'date':
          return new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
        case 'findings':
          return (b.findings?.length || 0) - (a.findings?.length || 0)
        case 'confidence':
          return b.confidence_score - a.confidence_score
        default:
          return 0
      }
    })
    
    setFilteredAnalyses(filtered)
  }) // NO DEPENDENCY ARRAY - ANTI-PATTERN!
  
  // ANTI-PATTERN 4: Inefficient event handlers created on every render
  const handleSearch = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSearchQuery(e.target.value)
  }
  
  const handleFilter = (e: React.ChangeEvent<HTMLSelectElement>) => {
    setFilterPriority(e.target.value)
  }
  
  const handleSort = (e: React.ChangeEvent<HTMLSelectElement>) => {
    setSortBy(e.target.value as 'date' | 'findings' | 'confidence')
  }
  
  const handleDelete = (id: string) => {
    setDeletingId(id)
    // Simulate deletion
    setTimeout(() => {
      setAnalyses(prev => prev.filter(a => a.id !== id))
      setDeletingId(null)
    }, 1000)
  }
  
  return (
    <div className="p-4">
      <h2>Problematic Component (Performance Issues)</h2>
      
      <div className="mb-4 space-y-2">
        <input 
          type="text" 
          placeholder="Search..." 
          onChange={handleSearch}
          className="border p-2 w-full"
        />
        
        <select onChange={handleFilter} className="border p-2">
          <option value="all">All Priorities</option>
          <option value="P0">Critical</option>
          <option value="P1">High</option>
        </select>
        
        <select onChange={handleSort} className="border p-2">
          <option value="date">Sort by Date</option>
          <option value="findings">Sort by Findings</option>
          <option value="confidence">Sort by Confidence</option>
        </select>
      </div>
      
      <div className="mb-4 text-sm">
        <p>📊 Performance Stats: {JSON.stringify(expensiveStats)}</p>
        <p>🔄 Renders: {perfMonitor.getStats().renders}</p>
        <p>⚡ Renders/sec: {perfMonitor.getStats().rendersPerSecond.toFixed(2)}</p>
      </div>
      
      <div className="space-y-2">
        {filteredAnalyses.slice(0, 10).map(analysis => (
          <div key={analysis.id} className="border p-2">
            <h4>{analysis.document_title}</h4>
            <p>Findings: {analysis.findings?.length || 0}</p>
            <p>Confidence: {(analysis.confidence_score * 100).toFixed(1)}%</p>
            <button 
              onClick={() => handleDelete(analysis.id)}
              disabled={deletingId === analysis.id}
              className="bg-red-500 text-white px-2 py-1 rounded"
            >
              {deletingId === analysis.id ? 'Deleting...' : 'Delete'}
            </button>
          </div>
        ))}
      </div>
    </div>
  )
}

// OPTIMIZED VERSION - Fixes all the anti-patterns
const OptimizedComponent = () => {
  const [analyses, setAnalyses] = useState<Analysis[]>(generateMockAnalyses(100))
  const [filteredAnalyses, setFilteredAnalyses] = useState<Analysis[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [filterPriority, setFilterPriority] = useState('all')
  const [sortBy, setSortBy] = useState<'date' | 'findings' | 'confidence'>('date')
  const [currentPage, setCurrentPage] = useState(1)
  const [pageSize] = useState(12)
  
  // FIX 1: Memoize expensive calculations
  const stats = React.useMemo(() => ({
    total: analyses.length,
    critical: analyses.filter(a => a.findings?.[0]?.priority === 'P0').length,
    high: analyses.filter(a => a.findings?.[0]?.priority === 'P1').length,
    avgConfidence: analyses.length > 0 
      ? Math.round(analyses.reduce((sum, a) => sum + a.confidence_score, 0) / analyses.length * 100)
      : 0
  }), [analyses]) // Only recalculate when analyses changes
  
  // FIX 2: Proper dependency array and debounced filtering
  useEffect(() => {
    const timeoutId = setTimeout(() => {
      console.log('✅ Optimized filtering running with proper dependencies')
      
      let filtered = [...analyses]
      
      if (searchQuery) {
        const query = searchQuery.toLowerCase()
        filtered = filtered.filter(analysis => 
          (analysis.document_title || '').toLowerCase().includes(query)
        )
      }
      
      if (filterPriority !== 'all') {
        filtered = filtered.filter(analysis => 
          analysis.findings?.[0]?.priority === filterPriority
        )
      }
      
      filtered.sort((a, b) => {
        switch (sortBy) {
          case 'date':
            return new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
          case 'findings':
            return (b.findings?.length || 0) - (a.findings?.length || 0)
          case 'confidence':
            return b.confidence_score - a.confidence_score
          default:
            return 0
        }
      })
      
      setFilteredAnalyses(filtered)
    }, 300) // Debounce for better UX
    
    return () => clearTimeout(timeoutId)
  }, [analyses, searchQuery, filterPriority, sortBy]) // Proper dependencies
  
  // FIX 3: Memoized event handlers
  const handleSearch = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    setSearchQuery(e.target.value)
  }, [])
  
  const handleFilter = useCallback((e: React.ChangeEvent<HTMLSelectElement>) => {
    setFilterPriority(e.target.value)
  }, [])
  
  const handleSort = useCallback((e: React.ChangeEvent<HTMLSelectElement>) => {
    setSortBy(e.target.value as 'date' | 'findings' | 'confidence')
  }, [])
  
  const handleDelete = useCallback((id: string) => {
    setDeletingId(id)
    setTimeout(() => {
      setAnalyses(prev => prev.filter(a => a.id !== id))
      setDeletingId(null)
    }, 1000)
  }, [])
  
  // FIX 4: Memoized analysis item component
  const AnalysisItem = memo(({ analysis }: { analysis: Analysis }) => (
    <div className="border p-2">
      <h4>{analysis.document_title}</h4>
      <p>Findings: {analysis.findings?.length || 0}</p>
      <p>Confidence: {(analysis.confidence_score * 100).toFixed(1)}%</p>
      <button 
        onClick={() => handleDelete(analysis.id)}
        disabled={deletingId === analysis.id}
        className="bg-red-500 text-white px-2 py-1 rounded"
      >
        {deletingId === analysis.id ? 'Deleting...' : 'Delete'}
      </button>
    </div>
  ))
  
  perfMonitor.logRender('OptimizedComponent')
  
  return (
    <div className="p-4">
      <h2>Optimized Component (Performance Fixed)</h2>
      
      <div className="mb-4 space-y-2">
        <input 
          type="text" 
          placeholder="Search..." 
          onChange={handleSearch}
          className="border p-2 w-full"
        />
        
        <select onChange={handleFilter} className="border p-2">
          <option value="all">All Priorities</option>
          <option value="P0">Critical</option>
          <option value="P1">High</option>
        </select>
        
        <select onChange={handleSort} className="border p-2">
          <option value="date">Sort by Date</option>
          <option value="findings">Sort by Findings</option>
          <option value="confidence">Sort by Confidence</option>
        </select>
      </div>
      
      <div className="mb-4 text-sm">
        <p>📊 Performance Stats: {JSON.stringify(stats)}</p>
        <p>🔄 Renders: {perfMonitor.getStats().renders}</p>
        <p>⚡ Renders/sec: {perfMonitor.getStats().rendersPerSecond.toFixed(2)}</p>
      </div>
      
      <div className="space-y-2">
        {filteredAnalyses.slice(0, 10).map(analysis => (
          <AnalysisItem key={analysis.id} analysis={analysis} />
        ))}
      </div>
    </div>
  )
}

// Test component to demonstrate the performance difference
export default function PerformanceTest() {
  const [showOptimized, setShowOptimized] = useState(false)
  
  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold mb-4">Frontend Performance Test</h1>
      
      <div className="mb-4">
        <button 
          onClick={() => setShowOptimized(!showOptimized)}
          className="bg-blue-500 text-white px-4 py-2 rounded mr-2"
        >
          Switch to {showOptimized ? 'Problematic' : 'Optimized'} Version
        </button>
        
        <button 
          onClick={() => perfMonitor.reset()}
          className="bg-gray-500 text-white px-4 py-2 rounded"
        >
          Reset Performance Monitor
        </button>
      </div>
      
      <div className="mb-4 p-4 bg-yellow-100 border">
        <p><strong>Instructions:</strong></p>
        <ol>
          <li>Open browser dev tools and watch the console</li>
          <li>Type in the search box rapidly</li>
          <li>Change filters and sort options</li>
          <li>Switch between problematic and optimized versions</li>
          <li>Compare render counts and performance</li>
        </ol>
      </div>
      
      {showOptimized ? <OptimizedComponent /> : <ProblematicComponent />}
    </div>
  )
}

// Export for testing
export { ProblematicComponent, OptimizedComponent, perfMonitor }
