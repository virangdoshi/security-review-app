'use client'

import React from 'react'

interface RiskGaugeProps {
  score: number
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
}

export default function RiskGauge({ score }: RiskGaugeProps) {
  const clamped = Math.max(0, Math.min(10, score))
  const percentage = (clamped / 10) * 100
  const radius = 70
  const circumference = 2 * Math.PI * radius
  const strokeDashoffset = circumference - (percentage / 100) * circumference

  const token = (() => {
    if (clamped >= 8) return { name: '--crit', label: 'CRITICAL' }
    if (clamped >= 6) return { name: '--bad', label: 'HIGH' }
    if (clamped >= 4) return { name: '--warn', label: 'MEDIUM' }
    return { name: '--ok', label: 'LOW' }
  })()

  const stroke = `rgb(var(${token.name}))`
  const tint = `rgb(var(${token.name}) / 0.14)`
  const edge = `rgb(var(${token.name}) / 0.35)`

  return (
    <div className="flex flex-col items-center">
      <div className="relative w-40 h-40">
        <svg className="transform -rotate-90 w-40 h-40" viewBox="0 0 192 192">
          <circle
            cx="96"
            cy="96"
            r={radius}
            stroke="rgb(var(--border))"
            strokeWidth="10"
            fill="none"
          />
          <circle
            cx="96"
            cy="96"
            r={radius}
            stroke={stroke}
            strokeWidth="10"
            fill="none"
            strokeDasharray={circumference}
            strokeDashoffset={strokeDashoffset}
            strokeLinecap="round"
            className="transition-all duration-700 ease-out"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <div className="text-4xl font-semibold font-mono text-fg tabular-nums">
            {clamped.toFixed(1)}
          </div>
          <div className="text-2xs font-medium mt-0.5 text-fg-muted uppercase tracking-wider">
            / 10
          </div>
        </div>
      </div>
      <div
        className="mt-3 px-2.5 py-1 rounded text-2xs font-semibold tracking-wider uppercase"
        style={{ backgroundColor: tint, color: stroke, border: `1px solid ${edge}` }}
      >
        {token.label} risk
      </div>
    </div>
  )
}
