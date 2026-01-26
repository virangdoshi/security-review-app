'use client';

import React from 'react';
import { Shield, Skull, Lock, AlertTriangle, Eye, TrendingUp } from 'lucide-react';

interface Threat {
  id?: string;
  title?: string;
  category: string;
  description: string;
  component?: string;
  likelihood: string;
  impact: string;
  stride_category?: string;
  owasp_category?: string;
  cwe_id?: string;
  mitre_technique?: string;
}

interface ThreatModelTableProps {
  threats: Threat[];
  darkMode: boolean;
}

export default function ThreatModelTable({ threats, darkMode }: ThreatModelTableProps) {
  const getStrideIcon = (category: string) => {
    const icons: Record<string, any> = {
      'Spoofing': Shield,
      'Tampering': AlertTriangle,
      'Repudiation': Eye,
      'Information Disclosure': Lock,
      'Denial of Service': Skull,
      'Elevation of Privilege': TrendingUp
    };
    return icons[category] || Shield;
  };

  const getLikelihoodColor = (likelihood: string) => {
    const lower = likelihood.toLowerCase();
    if (lower.includes('high') || lower.includes('very_high')) return darkMode ? 'text-red-400' : 'text-red-600';
    if (lower.includes('medium')) return darkMode ? 'text-yellow-400' : 'text-yellow-600';
    return darkMode ? 'text-green-400' : 'text-green-600';
  };

  const getImpactColor = (impact: string) => {
    const lower = impact.toLowerCase();
    if (lower.includes('high') || lower.includes('very_high')) return darkMode ? 'text-red-400' : 'text-red-600';
    if (lower.includes('medium')) return darkMode ? 'text-orange-400' : 'text-orange-600';
    return darkMode ? 'text-blue-400' : 'text-blue-600';
  };

  return (
    <div className={`rounded-lg border overflow-hidden ${darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-white border-slate-200'}`}>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className={`${darkMode ? 'bg-zinc-800/50' : 'bg-slate-50'}`}>
            <tr>
              <th className={`px-4 py-3 text-left font-semibold ${darkMode ? 'text-zinc-300' : 'text-slate-700'}`}>
                STRIDE Category
              </th>
              <th className={`px-4 py-3 text-left font-semibold ${darkMode ? 'text-zinc-300' : 'text-slate-700'}`}>
                Threat
              </th>
              <th className={`px-4 py-3 text-left font-semibold ${darkMode ? 'text-zinc-300' : 'text-slate-700'}`}>
                Component
              </th>
              <th className={`px-4 py-3 text-left font-semibold ${darkMode ? 'text-zinc-300' : 'text-slate-700'}`}>
                Likelihood
              </th>
              <th className={`px-4 py-3 text-left font-semibold ${darkMode ? 'text-zinc-300' : 'text-slate-700'}`}>
                Impact
              </th>
              <th className={`px-4 py-3 text-left font-semibold ${darkMode ? 'text-zinc-300' : 'text-slate-700'}`}>
                Mappings
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-800">
            {threats.map((threat, index) => {
              const Icon = getStrideIcon(threat.stride_category || threat.category);
              return (
                <tr
                  key={threat.id || index}
                  className={`transition-colors ${darkMode ? 'hover:bg-zinc-800/30' : 'hover:bg-slate-50'}`}
                >
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <Icon size={16} className={darkMode ? 'text-zinc-400' : 'text-slate-500'} />
                      <span className={`font-medium ${darkMode ? 'text-zinc-300' : 'text-slate-700'}`}>
                        {threat.stride_category || threat.category}
                      </span>
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <div className={`${darkMode ? 'text-zinc-400' : 'text-slate-600'}`}>
                      {threat.title || threat.description.substring(0, 60) + '...'}
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`text-xs px-2 py-1 rounded font-mono ${darkMode ? 'bg-zinc-800 text-zinc-400' : 'bg-slate-100 text-slate-600'}`}>
                      {threat.component || 'N/A'}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`font-semibold ${getLikelihoodColor(threat.likelihood)}`}>
                      {threat.likelihood}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`font-semibold ${getImpactColor(threat.impact)}`}>
                      {threat.impact}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1">
                      {threat.owasp_category && (
                        <span className={`text-xs px-2 py-0.5 rounded ${darkMode ? 'bg-purple-500/20 text-purple-400' : 'bg-purple-100 text-purple-700'}`}>
                          OWASP
                        </span>
                      )}
                      {threat.cwe_id && (
                        <span className={`text-xs px-2 py-0.5 rounded font-mono ${darkMode ? 'bg-blue-500/20 text-blue-400' : 'bg-blue-100 text-blue-700'}`}>
                          {threat.cwe_id}
                        </span>
                      )}
                      {threat.mitre_technique && (
                        <span className={`text-xs px-2 py-0.5 rounded font-mono ${darkMode ? 'bg-red-500/20 text-red-400' : 'bg-red-100 text-red-700'}`}>
                          {threat.mitre_technique}
                        </span>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
