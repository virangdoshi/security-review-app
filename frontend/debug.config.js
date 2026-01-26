// Debug configuration for enhanced logging and development tools
const debugConfig = {
  // Environment settings
  environment: process.env.NODE_ENV || 'development',
  debugMode: process.env.NEXT_PUBLIC_DEBUG_MODE === 'true',
  logLevel: process.env.LOG_LEVEL || 'info',
  
  // Logging configuration
  logging: {
    // Console logging levels
    levels: {
      error: 0,
      warn: 1,
      info: 2,
      debug: 3,
      trace: 4
    },
    
    // Enable/disable specific log categories
    categories: {
      api: process.env.DEBUG_API === 'true',
      components: process.env.DEBUG_COMPONENTS === 'true',
      mock: process.env.DEBUG_MOCK === 'true',
      network: process.env.DEBUG_NETWORK === 'true',
      performance: process.env.DEBUG_PERFORMANCE === 'true',
      ui: process.env.DEBUG_UI === 'true'
    },
    
    // Log formatting
    format: {
      timestamp: true,
      level: true,
      category: true,
      stackTrace: process.env.NODE_ENV === 'development'
    }
  },
  
  // Mock API debugging
  mockApi: {
    logRequests: process.env.DEBUG_MOCK_REQUESTS === 'true',
    logResponses: process.env.DEBUG_MOCK_RESPONSES === 'true',
    simulateDelays: process.env.MOCK_SIMULATE_DELAYS !== 'false',
    delayRange: {
      min: parseInt(process.env.MOCK_DELAY_MIN) || 1000,
      max: parseInt(process.env.MOCK_DELAY_MAX) || 3000
    },
    errorSimulation: process.env.MOCK_SIMULATE_ERRORS === 'true'
  },
  
  // Performance monitoring
  performance: {
    trackRenderTimes: process.env.DEBUG_PERFORMANCE === 'true',
    trackApiCalls: process.env.DEBUG_API === 'true',
    trackUserInteractions: process.env.DEBUG_UI === 'true',
    slowThreshold: {
      render: 100, // ms
      api: 2000, // ms
      interaction: 200 // ms
    }
  },
  
  // Component debugging
  components: {
    trackProps: process.env.DEBUG_COMPONENTS === 'true',
    trackState: process.env.DEBUG_COMPONENTS === 'true',
    trackLifecycle: process.env.DEBUG_COMPONENTS === 'true',
    hotReload: true
  },
  
  // Network debugging
  network: {
    logFetch: process.env.DEBUG_NETWORK === 'true',
    logWebSocket: process.env.DEBUG_NETWORK === 'true',
    trackErrors: true,
    trackSlowRequests: true,
    slowRequestThreshold: 5000 // ms
  }
}

// Create debug logger
const createLogger = (category) => {
  const config = debugConfig.logging.categories[category] || false
  
  if (!debugConfig.debugMode || !config) {
    return {
      error: () => {},
      warn: () => {},
      info: () => {},
      debug: () => {},
      trace: () => {}
    }
  }
  
  const log = (level, message, ...args) => {
    if (debugConfig.logging.levels[level] <= debugConfig.logging.levels[debugConfig.logLevel]) {
      const timestamp = debugConfig.logging.format.timestamp ? new Date().toISOString() : ''
      const prefix = `[${timestamp}] [${level.toUpperCase()}] [${category}]`
      
      switch (level) {
        case 'error':
          console.error(prefix, message, ...args)
          break
        case 'warn':
          console.warn(prefix, message, ...args)
          break
        case 'info':
          console.info(prefix, message, ...args)
          break
        case 'debug':
          console.debug(prefix, message, ...args)
          break
        case 'trace':
          console.trace(prefix, message, ...args)
          break
      }
    }
  }
  
  return {
    error: (message, ...args) => log('error', message, ...args),
    warn: (message, ...args) => log('warn', message, ...args),
    info: (message, ...args) => log('info', message, ...args),
    debug: (message, ...args) => log('debug', message, ...args),
    trace: (message, ...args) => log('trace', message, ...args)
  }
}

// Performance monitor
const performanceMonitor = {
  start: (label) => {
    if (debugConfig.performance.trackRenderTimes) {
      console.time(label)
    }
  },
  
  end: (label) => {
    if (debugConfig.performance.trackRenderTimes) {
      console.timeEnd(label)
    }
  },
  
  measure: (label, startMark, endMark) => {
    if (debugConfig.performance.trackRenderTimes) {
      console.timeLog(label, startMark, endMark)
    }
  }
}

// Mock API debugger
const mockApiDebugger = {
  logRequest: (method, url, payload) => {
    if (debugConfig.mockApi.logRequests) {
      const logger = createLogger('mock')
      logger.debug(`Mock API Request: ${method} ${url}`, payload)
    }
  },
  
  logResponse: (method, url, response, duration) => {
    if (debugConfig.mockApi.logResponses) {
      const logger = createLogger('mock')
      logger.debug(`Mock API Response: ${method} ${url} (${duration}ms)`, response)
    }
  },
  
  simulateDelay: async () => {
    if (debugConfig.mockApi.simulateDelays) {
      const delay = Math.random() * 
        (debugConfig.mockApi.delayRange.max - debugConfig.mockApi.delayRange.min) + 
        debugConfig.mockApi.delayRange.min
      
      const logger = createLogger('mock')
      logger.debug(`Simulating API delay: ${Math.round(delay)}ms`)
      
      return new Promise(resolve => setTimeout(resolve, delay))
    }
    return Promise.resolve()
  }
}

// Export debug utilities
export const debug = {
  config: debugConfig,
  logger: createLogger,
  performance: performanceMonitor,
  mockApi: mockApiDebugger,
  
  // Utility functions
  isDebugMode: () => debugConfig.debugMode,
  shouldLog: (category) => debugConfig.logging.categories[category] || false,
  
  // Development helpers
  logComponentRender: (componentName, props, state) => {
    if (debugConfig.components.trackProps) {
      const logger = createLogger('components')
      logger.debug(`Component rendered: ${componentName}`, { props, state })
    }
  },
  
  logApiCall: (method, url, payload) => {
    if (debugConfig.logging.categories.api) {
      const logger = createLogger('api')
      logger.debug(`API Call: ${method} ${url}`, payload)
    }
  },
  
  logError: (error, context) => {
    const logger = createLogger('error')
    logger.error('Application Error', { error, context })
  }
}

// Initialize debug utilities
if (typeof window !== 'undefined' && debugConfig.debugMode) {
  // Log to console immediately when debug config loads
  console.log('🐛 Debug Mode Enabled', {
    config: debugConfig,
    environment: {
      NODE_ENV: process.env.NODE_ENV,
      NEXT_PUBLIC_DEBUG_MODE: process.env.NEXT_PUBLIC_DEBUG_MODE,
      NEXT_PUBLIC_ENABLE_INTEGRATIONS: process.env.NEXT_PUBLIC_ENABLE_INTEGRATIONS
    }
  });
  
  // Add global error handler for debugging
  window.addEventListener('error', (event) => {
    console.error('🚨 Global Error:', {
      message: event.message,
      filename: event.filename,
      lineno: event.lineno,
      colno: event.colno,
      error: event.error
    });
    
    debug.logError(event.error, {
      filename: event.filename,
      lineno: event.lineno,
      colno: event.colno,
      message: event.message
    });
  });
  
  // Add unhandled promise rejection handler
  window.addEventListener('unhandledrejection', (event) => {
    console.error('🚨 Unhandled Promise Rejection:', {
      reason: event.reason,
      type: 'unhandledrejection'
    });
    
    debug.logError(event.reason, {
      type: 'unhandledrejection'
    });
  });
  
  // Log when debug utilities are ready
  console.log('✅ Debug utilities initialized', {
    availableCategories: Object.keys(debugConfig.logging.categories),
    logLevel: debugConfig.logLevel,
    mockApi: {
      logRequests: debugConfig.mockApi.logRequests,
      logResponses: debugConfig.mockApi.logResponses,
      simulateDelays: debugConfig.mockApi.simulateDelays
    },
    integrations: {
      enabled: process.env.NEXT_PUBLIC_ENABLE_INTEGRATIONS === 'true',
      mockMode: process.env.NEXT_PUBLIC_DEBUG_MODE === 'true'
    }
  });
}

export default debug
