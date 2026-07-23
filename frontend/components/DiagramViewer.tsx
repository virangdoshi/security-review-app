'use client'

import React, { useState, useRef } from 'react'
import { ZoomIn, ZoomOut, Maximize2, RotateCcw, X } from 'lucide-react'

interface DiagramViewerProps {
  diagramCode: string
  /** @deprecated Theme now comes from CSS tokens. */
  darkMode?: boolean
}

export default function DiagramViewer({ diagramCode }: DiagramViewerProps) {
  const [zoom, setZoom] = useState(1)
  const [isFullscreen, setIsFullscreen] = useState(false)
  const diagramRef = useRef<HTMLDivElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)

  const handleZoomIn = () => setZoom((prev) => Math.min(prev + 0.2, 3))
  const handleZoomOut = () => setZoom((prev) => Math.max(prev - 0.2, 0.5))
  const handleReset = () => setZoom(1)
  const toggleFullscreen = () => setIsFullscreen((f) => !f)

  const ToolbarButton = ({
    onClick,
    title,
    children,
  }: {
    onClick: () => void
    title: string
    children: React.ReactNode
  }) => (
    <button
      onClick={onClick}
      title={title}
      className="h-7 w-7 inline-flex items-center justify-center rounded text-fg-muted hover:text-fg hover:bg-panel-2 transition-colors"
    >
      {children}
    </button>
  )

  return (
    <>
      <div
        ref={containerRef}
        className="relative rounded-md border border-border bg-panel-2 overflow-hidden"
        style={{
          backgroundImage:
            'radial-gradient(circle, rgb(var(--border) / 0.6) 1px, transparent 1px)',
          backgroundSize: '20px 20px',
        }}
      >
        <div className="absolute top-2 right-2 z-10 flex items-center gap-0.5 p-1 rounded border border-border bg-panel/90 backdrop-blur-sm">
          <ToolbarButton onClick={handleZoomOut} title="Zoom out">
            <ZoomOut size={14} />
          </ToolbarButton>
          <ToolbarButton onClick={handleReset} title="Reset zoom">
            <RotateCcw size={14} />
          </ToolbarButton>
          <ToolbarButton onClick={handleZoomIn} title="Zoom in">
            <ZoomIn size={14} />
          </ToolbarButton>
          <div className="w-px h-4 bg-border mx-1" />
          <ToolbarButton onClick={toggleFullscreen} title="Fullscreen">
            <Maximize2 size={14} />
          </ToolbarButton>
        </div>

        <div className="p-6 overflow-auto" style={{ maxHeight: '600px' }}>
          <div
            ref={diagramRef}
            className="transition-transform duration-300 ease-out"
            style={{ transform: `scale(${zoom})`, transformOrigin: 'top left' }}
          >
            <pre className="text-xs font-mono p-4 rounded border border-border bg-panel text-fg">
              {diagramCode || 'No diagram available'}
            </pre>
            <div className="mt-3 text-2xs text-fg-subtle">
              Diagram visualization will render inline once Mermaid compatibility is resolved.
            </div>
          </div>
        </div>
      </div>

      {isFullscreen && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-6 animate-in">
          <button
            onClick={toggleFullscreen}
            aria-label="Close fullscreen"
            className="absolute top-4 right-4 h-9 w-9 inline-flex items-center justify-center rounded border border-border bg-panel/90 text-fg hover:bg-panel-2 transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
          <div className="w-full h-full overflow-auto p-6 panel">
            <div
              className="transition-transform duration-300 ease-out"
              style={{ transform: `scale(${zoom})`, transformOrigin: 'top left' }}
            >
              <pre className="text-xs font-mono p-4 rounded border border-border bg-panel-2 text-fg">
                {diagramCode || 'No diagram available'}
              </pre>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
