'use client'

import { useState, useEffect, useRef } from 'react'
import { MagnifyingGlassIcon, DocumentIcon, ChatBubbleLeftRightIcon, Cog6ToothIcon, ChartBarIcon, BookOpenIcon, ClockIcon } from '@heroicons/react/24/outline'

interface Command {
  id: string
  title: string
  description: string
  icon: React.ElementType
  action: () => void
  category: 'navigation' | 'analysis' | 'tools'
  shortcut?: string
}

export default function CommandPalette({ 
  isOpen, 
  onClose, 
  darkMode, 
  setActiveTab 
}: { 
  isOpen: boolean
  onClose: () => void
  darkMode: boolean
  setActiveTab: (tab: 'upload-document' | 'analysis' | 'chat' | 'knowledge' | 'metrics' | 'settings' | 'previous-reviews') => void 
}) {
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedIndex, setSelectedIndex] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)

  const commands: Command[] = [
    {
      id: 'upload',
      title: 'Upload Document',
      description: 'Upload a new security design document for analysis',
      icon: DocumentIcon,
      action: () => {
        setActiveTab('upload-document')
        onClose()
      },
      category: 'navigation',
      shortcut: '⌘U'
    },
    {
      id: 'analysis',
      title: 'Security Analysis',
      description: 'View detailed security analysis results',
      icon: ChartBarIcon,
      action: () => {
        setActiveTab('analysis')
        onClose()
      },
      category: 'analysis',
      shortcut: '⌘A'
    },
    {
      id: 'chat',
      title: 'AI assistant',
      description: 'Primary StackAI security assistant',
      icon: ChatBubbleLeftRightIcon,
      action: () => {
        if (typeof window !== 'undefined') window.location.href = '/managed-chat'
        onClose()
      },
      category: 'analysis',
      shortcut: '⌘C'
    },
    {
      id: 'history',
      title: 'Review History',
      description: 'View previous security reviews',
      icon: ClockIcon,
      action: () => {
        setActiveTab('previous-reviews')
        onClose()
      },
      category: 'tools',
      shortcut: '⌘H'
    },
    {
      id: 'settings',
      title: 'Settings',
      description: 'Configure application settings',
      icon: Cog6ToothIcon,
      action: () => {
        setActiveTab('settings')
        onClose()
      },
      category: 'tools',
      shortcut: '⌘S'
    }
  ]

  const filteredCommands = commands.filter(command =>
    command.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
    command.description.toLowerCase().includes(searchQuery.toLowerCase())
  )

  useEffect(() => {
    if (isOpen) {
      inputRef.current?.focus()
      setSelectedIndex(0)
    }
  }, [isOpen])

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (!isOpen) return

      if (e.key === 'Escape') {
        onClose()
      } else if (e.key === 'ArrowDown') {
        e.preventDefault()
        setSelectedIndex(prev => (prev + 1) % filteredCommands.length)
      } else if (e.key === 'ArrowUp') {
        e.preventDefault()
        setSelectedIndex(prev => (prev - 1 + filteredCommands.length) % filteredCommands.length)
      } else if (e.key === 'Enter') {
        e.preventDefault()
        filteredCommands[selectedIndex]?.action()
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, selectedIndex, filteredCommands])

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-20">
      {/* Backdrop */}
      <div 
        className="absolute inset-0 bg-black/50 backdrop-blur-sm"
        onClick={onClose}
      />
      
      {/* Command Palette */}
      <div className={`relative w-full max-w-2xl mx-4 ${darkMode ? 'bg-gray-800/95' : 'bg-white/95'} backdrop-blur-xl rounded-2xl shadow-2xl border ${darkMode ? 'border-gray-700' : 'border-gray-200'} overflow-hidden animate-scale-in`}>
        {/* Search Input */}
        <div className={`p-4 border-b ${darkMode ? 'border-gray-700' : 'border-gray-200'}`}>
          <div className="flex items-center gap-3">
            <MagnifyingGlassIcon className={`w-5 h-5 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`} />
            <input
              ref={inputRef}
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Type a command or search..."
              className={`flex-1 bg-transparent outline-none text-lg ${darkMode ? 'text-white placeholder-gray-400' : 'text-gray-900 placeholder-gray-500'}`}
            />
            <kbd className={`px-2 py-1 text-xs rounded ${darkMode ? 'bg-gray-700 text-gray-300' : 'bg-gray-100 text-gray-600'}`}>ESC</kbd>
          </div>
        </div>

        {/* Commands List */}
        <div className="max-h-96 overflow-y-auto">
          {filteredCommands.length === 0 ? (
            <div className={`p-8 text-center ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
              No commands found matching "{searchQuery}"
            </div>
          ) : (
            <div className="py-2">
              {filteredCommands.map((command, index) => {
                const Icon = command.icon
                const isSelected = index === selectedIndex
                
                return (
                  <button
                    key={command.id}
                    onClick={command.action}
                    className={`w-full flex items-center gap-4 px-4 py-3 transition-all duration-200 ${
                      isSelected
                        ? darkMode 
                          ? 'bg-primary-600/20 text-primary-400 border-l-2 border-primary-500'
                          : 'bg-primary-50 text-primary-600 border-l-2 border-primary-500'
                        : darkMode
                          ? 'text-gray-300 hover:bg-gray-700/50'
                          : 'text-gray-700 hover:bg-gray-100'
                    }`}
                  >
                    <div className={`p-2 rounded-lg ${isSelected ? (darkMode ? 'bg-primary-600' : 'bg-primary-500') : (darkMode ? 'bg-gray-700' : 'bg-gray-200')}`}>
                      <Icon className={`w-4 h-4 ${isSelected ? 'text-white' : (darkMode ? 'text-gray-300' : 'text-gray-600')}`} />
                    </div>
                    <div className="flex-1 text-left">
                      <div className="font-medium">{command.title}</div>
                      <div className={`text-sm ${isSelected ? 'opacity-80' : (darkMode ? 'text-gray-500' : 'text-gray-400')}`}>
                        {command.description}
                      </div>
                    </div>
                    {command.shortcut && (
                      <kbd className={`px-2 py-1 text-xs rounded ${isSelected ? 'bg-primary-700 text-primary-200' : (darkMode ? 'bg-gray-700 text-gray-300' : 'bg-gray-100 text-gray-600')}`}>
                        {command.shortcut}
                      </kbd>
                    )}
                  </button>
                )
              })}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className={`px-4 py-2 border-t ${darkMode ? 'border-gray-700' : 'border-gray-200'} flex items-center justify-between text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
          <div className="flex items-center gap-2">
            <kbd className={`px-1.5 py-0.5 rounded ${darkMode ? 'bg-gray-700' : 'bg-gray-100'}`}>↑↓</kbd>
            <span>Navigate</span>
          </div>
          <div className="flex items-center gap-2">
            <kbd className={`px-1.5 py-0.5 rounded ${darkMode ? 'bg-gray-700' : 'bg-gray-100'}`}>↵</kbd>
            <span>Select</span>
          </div>
          <div className="flex items-center gap-2">
            <kbd className={`px-1.5 py-0.5 rounded ${darkMode ? 'bg-gray-700' : 'bg-gray-100'}`}>ESC</kbd>
            <span>Close</span>
          </div>
        </div>
      </div>
    </div>
  )
}
