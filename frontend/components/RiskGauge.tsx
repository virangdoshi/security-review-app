'use client';

import React from 'react';

interface RiskGaugeProps {
  score: number; // 0-10
  darkMode: boolean;
}

export default function RiskGauge({ score, darkMode }: RiskGaugeProps) {
  const percentage = (score / 10) * 100;
  const circumference = 2 * Math.PI * 70; // radius = 70
  const strokeDashoffset = circumference - (percentage / 100) * circumference;
  
  // Determine color based on risk score
  const getColor = () => {
    if (score >= 8) return '#ef4444'; // red-500
    if (score >= 6) return '#f97316'; // orange-500
    if (score >= 4) return '#eab308'; // yellow-500
    return '#3b82f6'; // blue-500
  };

  const getRiskLevel = () => {
    if (score >= 8) return 'CRITICAL';
    if (score >= 6) return 'HIGH';
    if (score >= 4) return 'MEDIUM';
    return 'LOW';
  };

  return (
    <div className="flex flex-col items-center">
      <div className="relative w-48 h-48">
        <svg className="transform -rotate-90 w-48 h-48">
          {/* Background circle */}
          <circle
            cx="96"
            cy="96"
            r="70"
            stroke={darkMode ? '#27272a' : '#e5e7eb'}
            strokeWidth="12"
            fill="none"
          />
          {/* Progress circle */}
          <circle
            cx="96"
            cy="96"
            r="70"
            stroke={getColor()}
            strokeWidth="12"
            fill="none"
            strokeDasharray={circumference}
            strokeDashoffset={strokeDashoffset}
            strokeLinecap="round"
            className="transition-all duration-1000 ease-out"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <div className={`text-5xl font-bold font-mono ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            {score.toFixed(1)}
          </div>
          <div className={`text-sm font-semibold mt-1 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
            / 10
          </div>
        </div>
      </div>
      <div 
        className="mt-4 px-4 py-1.5 rounded-full text-xs font-bold tracking-wider"
        style={{ 
          backgroundColor: `${getColor()}20`,
          color: getColor(),
          border: `1px solid ${getColor()}40`
        }}
      >
        {getRiskLevel()} RISK
      </div>
    </div>
  );
}
