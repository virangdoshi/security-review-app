'use client'

import { Component } from '@/types'

interface TrustBoundaryVisualizationProps {
  components: Component[]
}

export default function TrustBoundaryVisualization({ components }: TrustBoundaryVisualizationProps) {
  const getBoundaryColor = (boundary: string) => {
    switch (boundary?.toLowerCase()) {
      case 'internal':
        return 'bg-green-100 border-green-300'
      case 'dmz':
      case 'perimeter':
        return 'bg-yellow-100 border-yellow-300'
      case 'external':
      case 'untrusted':
        return 'bg-red-100 border-red-300'
      default:
        return 'bg-gray-100 border-gray-300'
    }
  }

  const getBoundaryIcon = (boundary: string) => {
    switch (boundary?.toLowerCase()) {
      case 'internal':
        return '🔒'
      case 'dmz':
      case 'perimeter':
        return '⚠️'
      case 'external':
      case 'untrusted':
        return '🌐'
      default:
        return '❓'
    }
  }

  const groupedComponents = components.reduce((acc, component) => {
    const boundary = component.trust_boundary || 'unknown'
    if (!acc[boundary]) {
      acc[boundary] = []
    }
    acc[boundary].push(component)
    return acc
  }, {} as Record<string, Component[]>)

  const boundaryOrder = ['internal', 'dmz', 'perimeter', 'external', 'untrusted', 'unknown']

  return (
    <div className="space-y-4">
      {/* Trust Zones */}
      <div className="space-y-3">
        {boundaryOrder
          .filter(boundary => groupedComponents[boundary]?.length > 0)
          .map(boundary => (
            <div key={boundary} className={`border-2 rounded-lg p-4 ${getBoundaryColor(boundary)}`}>
              <div className="flex items-center space-x-2 mb-3">
                <span className="text-lg">{getBoundaryIcon(boundary)}</span>
                <h3 className="font-medium text-gray-900 capitalize">
                  {boundary === 'dmz' ? 'DMZ/Perimeter' : boundary === 'unknown' ? 'Unspecified' : boundary}
                </h3>
                <span className="text-sm text-gray-500">
                  ({groupedComponents[boundary].length} components)
                </span>
              </div>
              
              <div className="grid grid-cols-1 gap-2">
                {groupedComponents[boundary].map((component, index) => (
                  <div key={index} className="bg-white bg-opacity-60 rounded p-2 border border-gray-200">
                    <div className="flex items-center justify-between">
                      <div>
                        <div className="font-medium text-sm text-gray-900">{component.name}</div>
                        <div className="text-xs text-gray-500 capitalize">{component.type}</div>
                        {component.description && (
                          <div className="text-xs text-gray-600 mt-1 line-clamp-1">{component.description}</div>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
      </div>

      {/* Simple Flow Diagram */}
      <div className="mt-6">
        <h4 className="font-medium text-gray-900 mb-3">Data Flow Overview</h4>
        <div className="relative">
          {/* Connection Lines */}
          <div className="absolute inset-0 flex items-center justify-center">
            <div className="w-full h-0.5 bg-gray-300"></div>
          </div>
          
          {/* Trust Zones in Flow */}
          <div className="relative flex justify-between items-center">
            {boundaryOrder
              .filter(boundary => groupedComponents[boundary]?.length > 0)
              .map((boundary, index) => (
                <div key={boundary} className={`relative z-10 ${getBoundaryColor(boundary)} rounded-full p-3 border-2`}>
                  <div className="text-left">
                    <div className="text-lg mb-1">{getBoundaryIcon(boundary)}</div>
                    <div className="text-xs font-medium text-gray-900 capitalize">
                      {boundary === 'dmz' ? 'DMZ' : boundary === 'unknown' ? 'Unknown' : boundary}
                    </div>
                    <div className="text-xs text-gray-500">
                      {groupedComponents[boundary].length}
                    </div>
                  </div>
                </div>
              ))}
          </div>
        </div>
      </div>

      {/* Legend */}
      <div className="mt-4 p-3 bg-gray-50 rounded-lg">
        <h4 className="font-medium text-gray-900 mb-2 text-sm">Trust Zone Legend</h4>
        <div className="grid grid-cols-2 gap-2 text-xs">
          <div className="flex items-center space-x-2">
            <div className="w-3 h-3 bg-green-100 border border-green-300 rounded"></div>
            <span className="text-gray-700">Internal - Trusted</span>
          </div>
          <div className="flex items-center space-x-2">
            <div className="w-3 h-3 bg-yellow-100 border border-yellow-300 rounded"></div>
            <span className="text-gray-700">DMZ - Semi-trusted</span>
          </div>
          <div className="flex items-center space-x-2">
            <div className="w-3 h-3 bg-red-100 border border-red-300 rounded"></div>
            <span className="text-gray-700">External - Untrusted</span>
          </div>
          <div className="flex items-center space-x-2">
            <div className="w-3 h-3 bg-gray-100 border border-gray-300 rounded"></div>
            <span className="text-gray-700">Unknown - Unspecified</span>
          </div>
        </div>
      </div>
    </div>
  )
}
