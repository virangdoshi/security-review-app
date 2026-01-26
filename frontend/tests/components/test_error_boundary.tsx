/**
 * Test component to demonstrate error boundary functionality.
 * 
 * This test shows:
 * 1. Error boundary catching and displaying errors
 * 2. Retry functionality
 * 3. Development vs production error display
 * 4. Custom fallback components
 */

import React, { useState } from 'react'
import ErrorBoundary, { withErrorBoundary, useErrorHandler } from '../../components/ErrorBoundary'

// Test component that throws errors
const ErrorProneComponent = ({ shouldError = false }: { shouldError?: boolean }) => {
  const [counter, setCounter] = useState(0)
  
  if (shouldError) {
    throw new Error(`Test error at counter: ${counter}`)
  }
  
  return (
    <div className="p-4 border rounded">
      <h3>Error Prone Component</h3>
      <p>Counter: {counter}</p>
      <button 
        onClick={() => setCounter(c => c + 1)}
        className="px-2 py-1 bg-blue-500 text-white rounded"
      >
        Increment
      </button>
      <button 
        onClick={() => setCounter(c => c + 10)}
        className="px-2 py-1 bg-red-500 text-white rounded ml-2"
      >
        Increment by 10
      </button>
    </div>
  )
}

// Test component with async error
const AsyncErrorComponent = () => {
  const [data, setData] = useState<string | null>(null)
  const [shouldError, setShouldError] = useState(false)
  
  React.useEffect(() => {
    if (shouldError) {
      setTimeout(() => {
        throw new Error('Async error occurred')
      }, 100)
    }
  }, [shouldError])
  
  return (
    <div className="p-4 border rounded">
      <h3>Async Error Component</h3>
      <p>Data: {data || 'No data'}</p>
      <button 
        onClick={() => setShouldError(true)}
        className="px-2 py-1 bg-red-500 text-white rounded"
      >
        Trigger Async Error
      </button>
    </div>
  )
}

// Custom fallback component
const CustomFallback = ({ error, resetError, darkMode }: { 
  error: Error | null
  resetError: () => void
  darkMode: boolean 
}) => (
  <div className={`p-6 border rounded-lg text-center ${
    darkMode ? 'bg-purple-900/20 border-purple-800 text-purple-300' : 'bg-purple-50 border-purple-200 text-purple-900'
  }`}>
    <h3 className="text-lg font-semibold mb-2">Custom Error Fallback</h3>
    <p className="text-sm mb-4">This is a custom error boundary fallback!</p>
    <p className="text-xs mb-4">Error: {error?.message}</p>
    <button 
      onClick={resetError}
      className="px-4 py-2 bg-purple-600 text-white rounded"
    >
      Custom Retry
    </button>
  </div>
)

// Component using useErrorHandler hook
const HookErrorComponent = () => {
  const { captureError } = useErrorHandler()
  const [counter, setCounter] = useState(0)
  
  const handleError = () => {
    try {
      // Simulate an error
      throw new Error(`Hook error at counter: ${counter}`)
    } catch (error) {
      captureError(error as Error)
    }
  }
  
  return (
    <div className="p-4 border rounded">
      <h3>Hook Error Component</h3>
      <p>Counter: {counter}</p>
      <button 
        onClick={() => setCounter(c => c + 1)}
        className="px-2 py-1 bg-blue-500 text-white rounded mr-2"
      >
        Increment
      </button>
      <button 
        onClick={handleError}
        className="px-2 py-1 bg-red-500 text-white rounded"
      >
        Trigger Hook Error
      </button>
    </div>
  )
}

// Component wrapped with HOC
const HOCWrappedComponent = withErrorBoundary(ErrorProneComponent, {
  fallback: <div className="p-4 bg-yellow-100 border-yellow-300 border rounded">
    <h3 className="text-yellow-800">HOC Error Boundary Caught an Error!</h3>
  </div>
})

// Main test component
export default function ErrorBoundaryTest() {
  const [darkMode, setDarkMode] = useState(false)
  const [shouldError1, setShouldError1] = useState(false)
  const [shouldError2, setShouldError2] = useState(false)
  const [useCustomFallback, setUseCustomFallback] = useState(false)
  
  const handleError = (error: Error, errorInfo: React.ErrorInfo) => {
    console.log('Custom error handler:', error, errorInfo)
  }
  
  return (
    <div className={`min-h-screen p-8 ${darkMode ? 'bg-gray-900 text-white' : 'bg-gray-50 text-gray-900'}`}>
      <div className="max-w-6xl mx-auto">
        <h1 className="text-3xl font-bold mb-6">Error Boundary Test Suite</h1>
        
        {/* Controls */}
        <div className="mb-6 p-4 border rounded">
          <h2 className="text-xl font-semibold mb-4">Test Controls</h2>
          <div className="flex flex-wrap gap-4">
            <button 
              onClick={() => setDarkMode(!darkMode)}
              className="px-4 py-2 bg-gray-600 text-white rounded"
            >
              Toggle Dark Mode
            </button>
            <button 
              onClick={() => setShouldError1(!shouldError1)}
              className="px-4 py-2 bg-red-500 text-white rounded"
            >
              {shouldError1 ? 'Fix' : 'Trigger'} Error 1
            </button>
            <button 
              onClick={() => setShouldError2(!shouldError2)}
              className="px-4 py-2 bg-red-500 text-white rounded"
            >
              {shouldError2 ? 'Fix' : 'Trigger'} Error 2
            </button>
            <button 
              onClick={() => setUseCustomFallback(!useCustomFallback)}
              className="px-4 py-2 bg-purple-600 text-white rounded"
            >
              {useCustomFallback ? 'Use' : 'Use Custom'} Fallback
            </button>
          </div>
        </div>
        
        {/* Test Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          
          {/* Basic Error Boundary */}
          <div>
            <h3 className="text-lg font-semibold mb-2">Basic Error Boundary</h3>
            <ErrorBoundary darkMode={darkMode} onError={handleError}>
              <ErrorProneComponent shouldError={shouldError1} />
            </ErrorBoundary>
          </div>
          
          {/* Custom Fallback */}
          <div>
            <h3 className="text-lg font-semibold mb-2">Custom Fallback</h3>
            <ErrorBoundary 
              darkMode={darkMode}
              fallback={
                <CustomFallback 
                  error={new Error('Custom fallback error')}
                  resetError={() => setUseCustomFallback(false)}
                  darkMode={darkMode}
                />
              }
            >
              {useCustomFallback ? (
                <ErrorProneComponent shouldError={true} />
              ) : (
                <div className="p-4 border rounded">
                  <p>Click "Use Custom Fallback" to trigger custom error boundary</p>
                </div>
              )}
            </ErrorBoundary>
          </div>
          
          {/* Async Error */}
          <div>
            <h3 className="text-lg font-semibold mb-2">Async Error</h3>
            <ErrorBoundary darkMode={darkMode}>
              <AsyncErrorComponent />
            </ErrorBoundary>
          </div>
          
          {/* HOC Wrapped */}
          <div>
            <h3 className="text-lg font-semibold mb-2">HOC Wrapped Component</h3>
            <HOCWrappedComponent />
            <button 
              onClick={() => setShouldError2(!shouldError2)}
              className="mt-2 px-4 py-2 bg-red-500 text-white rounded"
            >
              {shouldError2 ? 'Fix' : 'Trigger'} HOC Error
            </button>
          </div>
          
          {/* Hook Error */}
          <div>
            <h3 className="text-lg font-semibold mb-2">Hook Error Handler</h3>
            <ErrorBoundary darkMode={darkMode}>
              <HookErrorComponent />
            </ErrorBoundary>
          </div>
          
          {/* Nested Error Boundaries */}
          <div>
            <h3 className="text-lg font-semibold mb-2">Nested Error Boundaries</h3>
            <ErrorBoundary darkMode={darkMode}>
              <div className="p-4 border rounded">
                <p>Outer Error Boundary</p>
                <ErrorBoundary darkMode={darkMode}>
                  <div className="p-2 border rounded mt-2">
                    <p>Inner Error Boundary</p>
                    <ErrorProneComponent shouldError={shouldError1} />
                  </div>
                </ErrorBoundary>
              </div>
            </ErrorBoundary>
          </div>
          
        </div>
        
        {/* Instructions */}
        <div className="mt-8 p-4 bg-blue-50 border-blue-200 border rounded">
          <h3 className="text-lg font-semibold text-blue-900 mb-2">Test Instructions</h3>
          <ol className="list-decimal list-inside text-blue-800 space-y-1">
            <li>Click "Trigger Error" buttons to test error boundaries</li>
            <li>Try the retry functionality in error states</li>
            <li>Toggle dark mode to test dark mode styling</li>
            <li>Check browser console for error logs</li>
            <li>In development mode, expand error details for stack traces</li>
            <li>Test different error boundary configurations</li>
          </ol>
        </div>
        
        {/* Environment Info */}
        <div className="mt-4 p-4 bg-gray-100 border-gray-300 border rounded">
          <h3 className="text-lg font-semibold text-gray-900 mb-2">Environment Info</h3>
          <div className="text-sm text-gray-700 space-y-1">
            <p><strong>Node Environment:</strong> {process.env.NODE_ENV}</p>
            <p><strong>Dark Mode:</strong> {darkMode ? 'Enabled' : 'Disabled'}</p>
            <p><strong>Error 1 State:</strong> {shouldError1 ? 'Triggered' : 'Normal'}</p>
            <p><strong>Error 2 State:</strong> {shouldError2 ? 'Triggered' : 'Normal'}</p>
          </div>
        </div>
      </div>
    </div>
  )
}

// Export components for individual testing
export { 
  ErrorProneComponent, 
  AsyncErrorComponent, 
  HookErrorComponent, 
  CustomFallback 
}
