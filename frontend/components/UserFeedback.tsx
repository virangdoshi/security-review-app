'use client'

import { useState, useEffect } from 'react'
import { 
  CheckCircleIcon,
  ExclamationTriangleIcon,
  InformationCircleIcon,
  LightBulbIcon,
  XMarkIcon,
  ArrowPathIcon,
  HandThumbUpIcon,
  HandThumbDownIcon
} from '@heroicons/react/24/outline'
import { useDarkMode } from '@/contexts/DarkModeContext'

export type FeedbackType = 'success' | 'error' | 'warning' | 'info' | 'tip'

interface FeedbackItem {
  id: string
  type: FeedbackType
  title: string
  message: string
  duration?: number
  dismissible?: boolean
  action?: {
    label: string
    onClick: () => void
  }
  feedback?: {
    question: string
    onHelpful: (helpful: boolean) => void
  }
}

interface UserFeedbackProps {
  feedbacks: FeedbackItem[]
  onDismiss: (id: string) => void
  className?: string
}

export default function UserFeedback({ 
  feedbacks, 
  onDismiss, 
  className = '' 
}: UserFeedbackProps) {
  const { darkMode } = useDarkMode()

  const getFeedbackStyles = (type: FeedbackType) => {
    switch (type) {
      case 'success':
        return {
          bg: darkMode ? 'bg-green-900/20 border-green-700/50' : 'bg-green-50 border-green-200',
          icon: 'text-green-500',
          title: darkMode ? 'text-green-400' : 'text-green-700',
          message: darkMode ? 'text-green-300' : 'text-green-600',
          action: darkMode ? 'bg-green-700 hover:bg-green-600' : 'bg-green-600 hover:bg-green-700'
        }
      case 'error':
        return {
          bg: darkMode ? 'bg-red-900/20 border-red-700/50' : 'bg-red-50 border-red-200',
          icon: 'text-red-500',
          title: darkMode ? 'text-red-400' : 'text-red-700',
          message: darkMode ? 'text-red-300' : 'text-red-600',
          action: darkMode ? 'bg-red-700 hover:bg-red-600' : 'bg-red-600 hover:bg-red-700'
        }
      case 'warning':
        return {
          bg: darkMode ? 'bg-yellow-900/20 border-yellow-700/50' : 'bg-yellow-50 border-yellow-200',
          icon: 'text-yellow-500',
          title: darkMode ? 'text-yellow-400' : 'text-yellow-700',
          message: darkMode ? 'text-yellow-300' : 'text-yellow-600',
          action: darkMode ? 'bg-yellow-700 hover:bg-yellow-600' : 'bg-yellow-600 hover:bg-yellow-700'
        }
      case 'tip':
        return {
          bg: darkMode ? 'bg-purple-900/20 border-purple-700/50' : 'bg-purple-50 border-purple-200',
          icon: 'text-purple-500',
          title: darkMode ? 'text-purple-400' : 'text-purple-700',
          message: darkMode ? 'text-purple-300' : 'text-purple-600',
          action: darkMode ? 'bg-purple-700 hover:bg-purple-600' : 'bg-purple-600 hover:bg-purple-700'
        }
      case 'info':
      default:
        return {
          bg: darkMode ? 'bg-blue-900/20 border-blue-700/50' : 'bg-blue-50 border-blue-200',
          icon: 'text-blue-500',
          title: darkMode ? 'text-blue-400' : 'text-blue-700',
          message: darkMode ? 'text-blue-300' : 'text-blue-600',
          action: darkMode ? 'bg-blue-700 hover:bg-blue-600' : 'bg-blue-600 hover:bg-blue-700'
        }
    }
  }

  const getFeedbackIcon = (type: FeedbackType): React.ComponentType<{ className?: string }> => {
    switch (type) {
      case 'success':
        return () => <CheckCircleIcon className="w-5 h-5" />
      case 'error':
        return () => <ExclamationTriangleIcon className="w-5 h-5" />
      case 'warning':
        return () => <ExclamationTriangleIcon className="w-5 h-5" />
      case 'tip':
        return () => <LightBulbIcon className="w-5 h-5" />
      case 'info':
      default:
        return () => <InformationCircleIcon className="w-5 h-5" />
    }
  }

  if (feedbacks.length === 0) return null

  return (
    <div className={`fixed top-4 right-4 z-50 space-y-2 max-w-md ${className}`}>
      {feedbacks.map((feedback) => {
        const styles = getFeedbackStyles(feedback.type)
        const Icon = getFeedbackIcon(feedback.type)

        return (
          <div
            key={feedback.id}
            className={`p-4 rounded-lg border shadow-lg backdrop-blur-sm transform transition-all duration-300 animate-in slide-in-from-right ${
              styles.bg
            }`}
          >
            <div className="flex items-start gap-3">
              {/* Icon */}
              <div className={`flex-shrink-0 ${styles.icon}`}>
                <Icon />
              </div>

              {/* Content */}
              <div className="flex-1 min-w-0">
                <h4 className={`font-medium mb-1 ${styles.title}`}>
                  {feedback.title}
                </h4>
                <p className={`text-sm leading-relaxed ${styles.message}`}>
                  {feedback.message}
                </p>

                {/* Action Button */}
                {feedback.action && (
                  <button
                    onClick={feedback.action.onClick}
                    className={`mt-2 px-3 py-1.5 rounded text-sm font-medium text-white transition-colors ${styles.action}`}
                  >
                    {feedback.action.label}
                  </button>
                )}

                {/* Feedback Section */}
                {feedback.feedback && (
                  <div className={`mt-3 pt-3 border-t ${darkMode ? 'border-gray-600' : 'border-gray-200'}`}>
                    <p className={`text-xs mb-2 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                      {feedback.feedback.question}
                    </p>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => feedback.feedback?.onHelpful(true)}
                        className={`flex items-center gap-1 px-2 py-1 rounded text-xs transition-colors ${
                          darkMode
                            ? 'hover:bg-gray-700 text-gray-400 hover:text-green-400'
                            : 'hover:bg-gray-100 text-gray-600 hover:text-green-600'
                        }`}
                      >
                        <HandThumbUpIcon className="w-3 h-3" />
                        Helpful
                      </button>
                      <button
                        onClick={() => feedback.feedback?.onHelpful(false)}
                        className={`flex items-center gap-1 px-2 py-1 rounded text-xs transition-colors ${
                          darkMode
                            ? 'hover:bg-gray-700 text-gray-400 hover:text-red-400'
                            : 'hover:bg-gray-100 text-gray-600 hover:text-red-600'
                        }`}
                      >
                        <HandThumbDownIcon className="w-3 h-3" />
                        Not Helpful
                      </button>
                    </div>
                  </div>
                )}
              </div>

              {/* Dismiss Button */}
              {feedback.dismissible !== false && (
                <button
                  onClick={() => onDismiss(feedback.id)}
                  className={`flex-shrink-0 p-1 rounded transition-colors ${
                    darkMode
                      ? 'hover:bg-gray-700 text-gray-400 hover:text-gray-300'
                      : 'hover:bg-gray-100 text-gray-500 hover:text-gray-700'
                  }`}
                >
                  <XMarkIcon className="w-4 h-4" />
                </button>
              )}
            </div>
          </div>
        )
      })}
    </div>
  )
}

// Hook for managing feedback state
export function useUserFeedback() {
  const [feedbacks, setFeedbacks] = useState<FeedbackItem[]>([])

  const addFeedback = (feedback: Omit<FeedbackItem, 'id'>) => {
    const id = Date.now().toString()
    const newFeedback = { ...feedback, id }
    
    setFeedbacks(prev => [...prev, newFeedback])

    // Auto-dismiss after duration if specified
    if (feedback.duration && feedback.duration > 0) {
      setTimeout(() => {
        dismissFeedback(id)
      }, feedback.duration)
    }

    return id
  }

  const dismissFeedback = (id: string) => {
    setFeedbacks(prev => prev.filter(f => f.id !== id))
  }

  const clearAllFeedbacks = () => {
    setFeedbacks([])
  }

  // Convenience methods
  const showSuccess = (title: string, message: string, options?: Partial<Omit<FeedbackItem, 'id' | 'type' | 'title' | 'message'>>) => {
    return addFeedback({ type: 'success', title, message, ...options })
  }

  const showError = (title: string, message: string, options?: Partial<Omit<FeedbackItem, 'id' | 'type' | 'title' | 'message'>>) => {
    return addFeedback({ type: 'error', title, message, ...options })
  }

  const showWarning = (title: string, message: string, options?: Partial<Omit<FeedbackItem, 'id' | 'type' | 'title' | 'message'>>) => {
    return addFeedback({ type: 'warning', title, message, ...options })
  }

  const showInfo = (title: string, message: string, options?: Partial<Omit<FeedbackItem, 'id' | 'type' | 'title' | 'message'>>) => {
    return addFeedback({ type: 'info', title, message, ...options })
  }

  const showTip = (title: string, message: string, options?: Partial<Omit<FeedbackItem, 'id' | 'type' | 'title' | 'message'>>) => {
    return addFeedback({ type: 'tip', title, message, ...options })
  }

  return {
    feedbacks,
    addFeedback,
    dismissFeedback,
    clearAllFeedbacks,
    showSuccess,
    showError,
    showWarning,
    showInfo,
    showTip
  }
}
