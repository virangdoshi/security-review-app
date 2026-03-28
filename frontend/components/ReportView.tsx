'use client';

import React, { useState } from 'react';
import { Activity, AlertCircle, CheckCircle, FileText, Shield, Clock, BarChart3, TrendingUp, Settings } from 'lucide-react';
import { formatToLocalDateTime } from '../lib/dateUtils';
import RiskGauge from './RiskGauge';
import DiagramViewer from './DiagramViewer';
import FindingCardAccordion from './FindingCardAccordion';
import ThreatModelTable from './ThreatModelTable';
import FrameworkDashboard from './FrameworkDashboard';
import ComplianceGapPanel from './ComplianceGapPanel';
import ArchitectureVisualization from './ArchitectureVisualization';
import BusinessImpactDashboard from './BusinessImpactDashboard';
import RemediationTimeline from './RemediationTimeline';
import PerformanceTransparencyPanel from './PerformanceTransparencyPanel';
import EnhancedRawOutputViewer from './EnhancedRawOutputViewer';

interface ReportViewProps {
  analysis: any;
  darkMode: boolean;
}

export default function ReportView({ analysis, darkMode }: ReportViewProps) {
  const [activeTab, setActiveTab] = useState('overview')
  
  // Calculate risk score (0-10) based on findings
  const calculateRiskScore = () => {
    if (!analysis?.findings) return 0;
    const criticalCount = analysis.findings.filter((f: any) => f.severity === 'critical').length;
    const highCount = analysis.findings.filter((f: any) => f.severity === 'high').length;
    const mediumCount = analysis.findings.filter((f: any) => f.severity === 'medium').length;
    
    // Weighted score calculation
    const score = Math.min(10, (criticalCount * 3 + highCount * 2 + mediumCount * 1) / 2);
    return parseFloat(score.toFixed(1));
  };

  const riskScore = calculateRiskScore();
  const totalFindings = analysis?.findings?.length || 0;
  const criticalFindings = analysis?.findings?.filter((f: any) => f.severity === 'critical').length || 0;
  const complianceStatus = criticalFindings === 0 ? 'PASS' : 'FAIL';

  // Generate mock Mermaid diagram if not present
  const diagramCode = analysis?.diagram || `
graph TD
    A[User] -->|HTTPS| B[Load Balancer]
    B --> C[API Gateway]
    C --> D[Auth Service]
    C --> E[Application Server]
    E --> F[(Database)]
    E --> G[Cache]
    
    style A fill:#3b82f6,stroke:#2563eb,color:#fff
    style B fill:#8b5cf6,stroke:#7c3aed,color:#fff
    style C fill:#ec4899,stroke:#db2777,color:#fff
    style D fill:#f59e0b,stroke:#d97706,color:#fff
    style E fill:#10b981,stroke:#059669,color:#fff
    style F fill:#ef4444,stroke:#dc2626,color:#fff
    style G fill:#06b6d4,stroke:#0891b2,color:#fff
  `;

  return (
    <div className={`min-h-screen ${darkMode ? 'bg-zinc-950' : 'bg-slate-50'}`}>
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
        
        {/* Navigation Tabs */}
        <div className={`rounded-xl border p-2 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-slate-200'}`}>
          <div className="flex space-x-1">
            {[
              { id: 'overview', label: 'Overview', icon: <BarChart3 size={16} /> },
              { id: 'frameworks', label: 'Frameworks', icon: <Shield size={16} /> },
              { id: 'compliance', label: 'Compliance', icon: <CheckCircle size={16} /> },
              { id: 'architecture', label: 'Architecture', icon: <Settings size={16} /> },
              { id: 'impact', label: 'Business Impact', icon: <TrendingUp size={16} /> },
              { id: 'remediation', label: 'Remediation', icon: <Clock size={16} /> },
              { id: 'performance', label: 'Performance', icon: <Activity size={16} /> },
              { id: 'raw', label: 'Raw Output', icon: <FileText size={16} /> }
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center space-x-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
                  activeTab === tab.id
                    ? darkMode 
                      ? 'bg-zinc-800 text-white border-zinc-700' 
                      : 'bg-slate-100 text-slate-900 border-slate-300'
                    : darkMode
                      ? 'text-zinc-400 hover:text-zinc-300 hover:bg-zinc-800'
                      : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
                }`}
              >
                {tab.icon}
                <span>{tab.label}</span>
              </button>
            ))}
          </div>
        </div>

        {/* Tab Content */}
        {activeTab === 'overview' && (
          <div className="space-y-8">
            {/* Hero Section - Risk Dashboard */}
            <div className={`rounded-xl border p-8 relative ${darkMode ? 'bg-gradient-to-br from-zinc-900 to-zinc-900/50 border-zinc-800' : 'bg-gradient-to-br from-white to-slate-50 border-slate-200'}`}>
              {/* Duration Display - Top Right - Only when complete */}
              {analysis?.duration_seconds && (
                <div className="absolute top-2 right-2 text-[10px] text-gray-400 flex items-center space-x-1">
                  <Clock size={10} />
                  <span>{analysis.duration_seconds.toFixed(1)}s</span>
                </div>
              )}
              
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 items-center">
                
                {/* Risk Gauge */}
                <div className="flex justify-center lg:justify-start">
                  <RiskGauge score={riskScore} darkMode={darkMode} />
                </div>

                {/* Quick Stats */}
                <div className="lg:col-span-2 grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div className={`p-6 rounded-lg border transition-all hover:scale-105 ${
                    darkMode ? 'bg-zinc-800/50 border-zinc-700' : 'bg-white border-slate-200'
                  }`}>
                    <div className="flex items-center gap-3 mb-2">
                      <FileText size={24} className={darkMode ? 'text-blue-400' : 'text-blue-600'} />
                      <span className={`text-sm font-semibold ${darkMode ? 'text-zinc-400' : 'text-slate-600'}`}>
                        Total Findings
                      </span>
                    </div>
                    <div className={`text-3xl font-bold font-mono ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                      {totalFindings}
                    </div>
                  </div>

                  <div className={`p-6 rounded-lg border transition-all hover:scale-105 ${
                    darkMode ? 'bg-zinc-800/50 border-zinc-700' : 'bg-white border-slate-200'
                  }`}>
                    <div className="flex items-center gap-3 mb-2">
                      <AlertCircle size={24} className="text-red-500" />
                      <span className={`text-sm font-semibold ${darkMode ? 'text-zinc-400' : 'text-slate-600'}`}>
                        Critical Issues
                      </span>
                    </div>
                    <div className={`text-3xl font-bold font-mono ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                      {criticalFindings}
                    </div>
                  </div>

                  <div className={`p-6 rounded-lg border transition-all hover:scale-105 ${
                    darkMode ? 'bg-zinc-800/50 border-zinc-700' : 'bg-white border-slate-200'
                  }`}>
                    <div className="flex items-center gap-3 mb-2">
                      {complianceStatus === 'PASS' ? (
                        <CheckCircle size={24} className="text-green-500" />
                      ) : (
                        <AlertCircle size={24} className="text-red-500" />
                      )}
                      <span className={`text-sm font-semibold ${darkMode ? 'text-zinc-400' : 'text-slate-600'}`}>
                        Compliance
                      </span>
                    </div>
                    <div className={`text-2xl font-bold ${
                      complianceStatus === 'PASS' ? 'text-green-500' : 'text-red-500'
                    }`}>
                      {complianceStatus}
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Performance Summary */}
            {analysis?.duration_seconds && (
              <div className={`rounded-lg border p-6 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-slate-200'}`}>
                <h3 className={`text-lg font-semibold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  <Clock size={20} className={darkMode ? 'text-blue-400' : 'text-blue-600'} />
                  Performance Metrics
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                  <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800/50' : 'bg-slate-50'}`}>
                    <div className={`text-2xl font-bold font-mono ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                      {analysis.duration_seconds.toFixed(1)}s
                    </div>
                    <div className={`text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-600'}`}>Total Duration</div>
                  </div>
                  {analysis.processing_duration_seconds && (
                    <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800/50' : 'bg-slate-50'}`}>
                      <div className={`text-2xl font-bold font-mono ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                        {analysis.processing_duration_seconds.toFixed(1)}s
                      </div>
                      <div className={`text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-600'}`}>Processing Time</div>
                    </div>
                  )}
                  {analysis.setup_duration_seconds && (
                    <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800/50' : 'bg-slate-50'}`}>
                      <div className={`text-2xl font-bold font-mono ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                        {analysis.setup_duration_seconds.toFixed(1)}s
                      </div>
                      <div className={`text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-600'}`}>Setup Time</div>
                    </div>
                  )}
                  <div className={`p-4 rounded-lg ${darkMode ? 'bg-zinc-800/50' : 'bg-slate-50'}`}>
                    <div className={`text-2xl font-bold font-mono ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                      {analysis.components?.length || 0}
                    </div>
                    <div className={`text-sm ${darkMode ? 'text-zinc-400' : 'text-slate-600'}`}>Components/sec</div>
                  </div>
                </div>
                {analysis.started_at && analysis.completed_at && (
                  <div className={`mt-4 text-xs ${darkMode ? 'text-zinc-500' : 'text-slate-500'}`}>
                    Started: {formatToLocalDateTime(analysis.started_at)} | 
                    Completed: {formatToLocalDateTime(analysis.completed_at)}
                  </div>
                )}
              </div>
            )}

            {/* Executive Summary */}
            {analysis?.summary?.executive_summary && (
              <div className={`rounded-lg border p-6 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-slate-200'}`}>
                <h2 className={`text-xl font-bold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  <Activity size={24} className={darkMode ? 'text-blue-400' : 'text-blue-600'} />
                  Executive Summary
                </h2>
                <p className={`text-sm leading-relaxed ${darkMode ? 'text-zinc-400' : 'text-slate-600'}`}>
                  {analysis.summary.executive_summary}
                </p>
              </div>
            )}

            {/* Interactive Diagram Viewer */}
            <div>
              <h2 className={`text-xl font-bold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                <Shield size={24} className={darkMode ? 'text-purple-400' : 'text-purple-600'} />
                System Architecture Blueprint
              </h2>
              <DiagramViewer diagramCode={diagramCode} darkMode={darkMode} />
            </div>

            {/* Threat Model Table */}
            {analysis?.threats && analysis.threats.length > 0 && (
              <div>
                <h2 className={`text-xl font-bold mb-4 flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  <Shield size={24} className={darkMode ? 'text-red-400' : 'text-red-600'} />
                  STRIDE Threat Model
                  <span className={`text-sm font-normal px-3 py-1 rounded-full ${darkMode ? 'bg-zinc-800 text-zinc-400' : 'bg-slate-100 text-slate-600'}`}>
                    {analysis.threats.length} threats identified
                  </span>
                </h2>
                <ThreatModelTable threats={analysis.threats} darkMode={darkMode} />
              </div>
            )}

            {/* Security Findings - Accordion List */}
            {analysis?.findings && analysis.findings.length > 0 && (
              <div>
                <div className="flex items-center justify-between mb-4">
                  <h2 className={`text-xl font-bold flex items-center gap-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    <AlertCircle size={24} className={darkMode ? 'text-orange-400' : 'text-orange-600'} />
                    Security Findings
                  </h2>
                  <div className="flex gap-2">
                    <span className={`text-xs px-3 py-1.5 rounded-full font-semibold ${darkMode ? 'bg-red-500/20 text-red-400 border border-red-500/30' : 'bg-red-100 text-red-700 border border-red-200'}`}>
                      {analysis.findings.filter((f: any) => f.severity === 'critical').length} Critical
                    </span>
                    <span className={`text-xs px-3 py-1.5 rounded-full font-semibold ${darkMode ? 'bg-orange-500/20 text-orange-400 border border-orange-500/30' : 'bg-orange-100 text-orange-700 border border-orange-200'}`}>
                      {analysis.findings.filter((f: any) => f.severity === 'high').length} High
                    </span>
                    <span className={`text-xs px-3 py-1.5 rounded-full font-semibold ${darkMode ? 'bg-yellow-500/20 text-yellow-400 border border-yellow-500/30' : 'bg-yellow-100 text-yellow-700 border border-yellow-200'}`}>
                      {analysis.findings.filter((f: any) => f.severity === 'medium').length} Medium
                    </span>
                  </div>
                </div>
                <div className="space-y-3">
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

            {/* Components Section */}
            {analysis?.components && analysis.components.length > 0 && (
              <div className={`rounded-lg border p-6 ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-slate-200'}`}>
                <h2 className={`text-xl font-bold mb-4 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  System Components
                </h2>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {analysis.components.map((component: any, index: number) => (
                    <div
                      key={component.id || index}
                      className={`p-4 rounded-lg border transition-all hover:scale-105 ${
                        darkMode ? 'bg-zinc-800/50 border-zinc-700 hover:border-zinc-600' : 'bg-slate-50 border-slate-200 hover:border-slate-300'
                      }`}
                    >
                      <div className={`font-semibold mb-1 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                        {component.name}
                      </div>
                      <div className={`text-xs px-2 py-1 rounded inline-block mb-2 ${darkMode ? 'bg-zinc-700 text-zinc-300' : 'bg-slate-200 text-slate-700'}`}>
                        {component.type}
                      </div>
                      {component.description && (
                        <p className={`text-sm mt-2 ${darkMode ? 'text-zinc-400' : 'text-slate-600'}`}>
                          {component.description}
                        </p>
                      )}
                      {component.related_features && component.related_features.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-1">
                          {component.related_features.map((feature: string, idx: number) => (
                            <span
                              key={idx}
                              className={`text-xs px-2 py-0.5 rounded ${darkMode ? 'bg-blue-500/20 text-blue-400' : 'bg-blue-100 text-blue-700'}`}
                            >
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

        {activeTab === 'frameworks' && <FrameworkDashboard analysis={analysis} darkMode={darkMode} />}
        {activeTab === 'compliance' && <ComplianceGapPanel analysis={analysis} darkMode={darkMode} />}
        {activeTab === 'architecture' && <ArchitectureVisualization analysis={analysis} darkMode={darkMode} />}
        {activeTab === 'impact' && <BusinessImpactDashboard analysis={analysis} darkMode={darkMode} />}
        {activeTab === 'remediation' && <RemediationTimeline analysis={analysis} darkMode={darkMode} />}
        {activeTab === 'performance' && <PerformanceTransparencyPanel analysis={analysis} darkMode={darkMode} />}
        {activeTab === 'raw' && <EnhancedRawOutputViewer analysis={analysis} darkMode={darkMode} />}
      </div>
    </div>
  );
}
