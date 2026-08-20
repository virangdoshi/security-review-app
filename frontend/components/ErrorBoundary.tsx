'use client'

import React, { Component, ErrorInfo, ReactNode } from 'react'
import { apiClient } from '@/lib/apiClient'

interface Props {
  children: ReactNode
  fallback?: ReactNode
  onError?: (error: Error, errorInfo: ErrorInfo) => void
  darkMode?: boolean
}

interface State {
  hasError: boolean
  error: Error | null
  errorInfo: ErrorInfo | null
}

class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = {
      hasError: false,
      error: null,
      errorInfo: null
    }
  }

  static getDerivedStateFromError(error: Error): State {
    return {
      hasError: true,
      error,
      errorInfo: null
    }
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    this.setState({
      error,
      errorInfo
    })

    // Log error to console
    console.error('Error Boundary caught an error:', error, errorInfo)

    // Call custom error handler if provided
    if (this.props.onError) {
      this.props.onError(error, errorInfo)
    }

    // Log to external service in production
    if (typeof window !== 'undefined' && process.env.NODE_ENV === 'production') {
      this.logErrorToService(error, errorInfo)
    }
  }

  private logErrorToService = (error: Error, errorInfo: ErrorInfo) => {
    try {
      // In a real app, you would send this to your error tracking service
      // like Sentry, LogRocket, or your own API
      const errorData = {
        message: error.message,
        stack: error.stack,
        componentStack: errorInfo.componentStack,
        timestamp: new Date().toISOString(),
        userAgent: navigator.userAgent,
        url: window.location.href
      }

      // Example: Send to your error tracking API
      apiClient('/api/errors', {
        method: 'POST',
        skipAuthRedirect: true,
        body: JSON.stringify(errorData),
      }).catch(err => {
        console.error('Failed to log error to service:', err)
      })
    } catch (err) {
      console.error('Error in error logging:', err)
    }
  }

  private handleRetry = () => {
    this.setState({
      hasError: false,
      error: null,
      errorInfo: null
    })
  }

  private handleReload = () => {
    window.location.reload()
  }

  render() {
    if (this.state.hasError) {
      // Custom fallback UI
      if (this.props.fallback) {
        return this.props.fallback
      }

      const { error, errorInfo } = this.state

      return (
        <div className="min-h-screen bg-bg flex items-center justify-center p-4">
          <div className="panel max-w-md w-full p-6 space-y-4">
            <div className="flex justify-center">
              <div
                className="w-11 h-11 rounded-full inline-flex items-center justify-center"
                style={{ backgroundColor: 'rgb(var(--bad) / 0.12)', color: 'rgb(var(--bad))' }}
              >
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L4.082 16.5c-.77.833.192 2.5 1.732 2.5z"
                  />
                </svg>
              </div>
            </div>

            <div className="text-center space-y-1.5">
              <h1 className="text-base font-semibold text-fg">Something went wrong</h1>
              <p className="text-xs text-fg-muted">
                An unexpected error occurred. The error has been logged for our team.
              </p>
            </div>

            {process.env.NODE_ENV === 'development' && error && (
              <details className="mt-3 p-3 rounded border border-border bg-panel-2 text-2xs text-fg-muted">
                <summary className="cursor-pointer font-semibold mb-2 text-fg">
                  Error details (development)
                </summary>
                <div className="space-y-2">
                  <div>
                    <strong className="text-fg">Error:</strong>
                    <pre className="whitespace-pre-wrap mt-1 font-mono">{error.toString()}</pre>
                  </div>
                  {error.stack && (
                    <div>
                      <strong className="text-fg">Stack:</strong>
                      <pre className="whitespace-pre-wrap mt-1 font-mono">{error.stack}</pre>
                    </div>
                  )}
                  {errorInfo?.componentStack && (
                    <div>
                      <strong className="text-fg">Component stack:</strong>
                      <pre className="whitespace-pre-wrap mt-1 font-mono">
                        {errorInfo.componentStack}
                      </pre>
                    </div>
                  )}
                </div>
              </details>
            )}

            <div className="flex flex-col sm:flex-row gap-2 pt-1">
              <button onClick={this.handleRetry} className="btn btn-primary flex-1">
                Try again
              </button>
              <button onClick={this.handleReload} className="btn btn-secondary flex-1">
                Reload page
              </button>
            </div>

            <div className="text-center text-2xs text-fg-subtle pt-1">
              <p>If this persists, contact support.</p>
              <p className="mt-0.5 font-mono">Error ID: {this.generateErrorId()}</p>
            </div>
          </div>
        </div>
      )
    }

    return this.props.children
  }

  private generateErrorId = (): string => {
    // Generate a unique error ID for tracking
    const timestamp = Date.now().toString(36)
    const randomStr = Math.random().toString(36).substring(2, 8)
    return `ERR-${timestamp}-${randomStr}`.toUpperCase()
  }
}

export default ErrorBoundary

// HOC for easier usage
export function withErrorBoundary<P extends object>(
  Component: React.ComponentType<P>,
  errorBoundaryProps?: Omit<Props, 'children'>
) {
  const WrappedComponent = (props: P) => (
    <ErrorBoundary {...errorBoundaryProps}>
      <Component {...props} />
    </ErrorBoundary>
  )

  WrappedComponent.displayName = `withErrorBoundary(${Component.displayName || Component.name})`

  return WrappedComponent
}

// Hook for functional components
export function useErrorHandler() {
  const [error, setError] = React.useState<Error | null>(null)

  const resetError = React.useCallback(() => {
    setError(null)
  }, [])

  const captureError = React.useCallback((error: Error) => {
    console.error('Error captured by useErrorHandler:', error)
    setError(error)
  }, [])

  // Throw error to be caught by ErrorBoundary
  React.useEffect(() => {
    if (error) {
      throw error
    }
  }, [error])

  return { captureError, resetError }
}
