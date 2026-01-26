'use client';

import React, { useState, useRef } from 'react';
import { ZoomIn, ZoomOut, Maximize2, RotateCcw } from 'lucide-react';

interface DiagramViewerProps {
  diagramCode: string;
  darkMode: boolean;
}

export default function DiagramViewer({ diagramCode, darkMode }: DiagramViewerProps) {
  const [zoom, setZoom] = useState(1);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const diagramRef = useRef<HTMLDivElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const handleZoomIn = () => setZoom(prev => Math.min(prev + 0.2, 3));
  const handleZoomOut = () => setZoom(prev => Math.max(prev - 0.2, 0.5));
  const handleReset = () => setZoom(1);
  const toggleFullscreen = () => setIsFullscreen(!isFullscreen);

  return (
    <>
      <div 
        ref={containerRef}
        className={`relative rounded-lg border overflow-hidden ${
          darkMode ? 'bg-zinc-900 border-zinc-800' : 'bg-slate-50 border-slate-200'
        }`}
        style={{
          backgroundImage: darkMode 
            ? 'radial-gradient(circle, rgba(255,255,255,0.05) 1px, transparent 1px)'
            : 'radial-gradient(circle, rgba(0,0,0,0.05) 1px, transparent 1px)',
          backgroundSize: '20px 20px'
        }}
      >
        {/* Toolbar */}
        <div className={`absolute top-4 right-4 z-10 flex gap-2 p-2 rounded-lg backdrop-blur-sm ${
          darkMode ? 'bg-zinc-800/90 border border-zinc-700' : 'bg-white/90 border border-slate-200'
        }`}>
          <button
            onClick={handleZoomOut}
            className={`p-2 rounded transition-all hover:scale-110 ${
              darkMode ? 'hover:bg-zinc-700 text-zinc-300' : 'hover:bg-slate-100 text-slate-600'
            }`}
            title="Zoom Out"
          >
            <ZoomOut size={18} />
          </button>
          <button
            onClick={handleReset}
            className={`p-2 rounded transition-all hover:scale-110 ${
              darkMode ? 'hover:bg-zinc-700 text-zinc-300' : 'hover:bg-slate-100 text-slate-600'
            }`}
            title="Reset Zoom"
          >
            <RotateCcw size={18} />
          </button>
          <button
            onClick={handleZoomIn}
            className={`p-2 rounded transition-all hover:scale-110 ${
              darkMode ? 'hover:bg-zinc-700 text-zinc-300' : 'hover:bg-slate-100 text-slate-600'
            }`}
            title="Zoom In"
          >
            <ZoomIn size={18} />
          </button>
          <div className={`w-px ${darkMode ? 'bg-zinc-700' : 'bg-slate-200'}`} />
          <button
            onClick={toggleFullscreen}
            className={`p-2 rounded transition-all hover:scale-110 ${
              darkMode ? 'hover:bg-zinc-700 text-zinc-300' : 'hover:bg-slate-100 text-slate-600'
            }`}
            title="Fullscreen"
          >
            <Maximize2 size={18} />
          </button>
        </div>

        {/* Diagram Container */}
        <div className="p-8 overflow-auto" style={{ maxHeight: '600px' }}>
          <div
            ref={diagramRef}
            className="transition-transform duration-300 ease-out"
            style={{ transform: `scale(${zoom})`, transformOrigin: 'top left' }}
          >
            <pre className={`text-sm font-mono p-6 rounded-lg ${
              darkMode ? 'bg-zinc-800 text-zinc-300' : 'bg-slate-100 text-slate-700'
            }`}>
              {diagramCode || 'No diagram available'}
            </pre>
            <div className={`mt-4 text-xs ${darkMode ? 'text-zinc-500' : 'text-slate-500'}`}>
              Note: Diagram visualization will be available once Mermaid compatibility is resolved.
            </div>
          </div>
        </div>
      </div>

      {/* Fullscreen Modal */}
      {isFullscreen && (
        <div className="fixed inset-0 z-50 bg-black/95 flex items-center justify-center p-8">
          <button
            onClick={toggleFullscreen}
            className="absolute top-4 right-4 p-3 rounded-lg bg-white/10 hover:bg-white/20 text-white transition-all"
          >
            <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
          <div className="w-full h-full overflow-auto p-8">
            <div
              className="transition-transform duration-300 ease-out"
              style={{ transform: `scale(${zoom})`, transformOrigin: 'top left' }}
            >
              <pre className="text-sm font-mono p-6 rounded-lg bg-zinc-800 text-zinc-300">
                {diagramCode || 'No diagram available'}
              </pre>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
