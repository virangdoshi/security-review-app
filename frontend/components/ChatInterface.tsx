'use client'

import { useState, useRef, useEffect } from 'react'
import { Analysis, ChatMessage, Finding } from '@/types'
import { PaperAirplaneIcon, ChatBubbleLeftRightIcon, DocumentTextIcon } from '@heroicons/react/24/outline'
import { formatToLocalDate, formatToLocalTime } from '../lib/dateUtils'

interface ChatInterfaceProps {
  analysis?: Analysis
  pendingAnalysis?: { analysis_id: string; status: string; message: string } | null
  selectedFinding?: Finding | null
  darkMode?: boolean
}

export default function ChatInterface({ analysis, pendingAnalysis, selectedFinding, darkMode = false }: ChatInterfaceProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [inputMessage, setInputMessage] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const messagesEndRef = useRef<HTMLDivElement>(null)

  // Show loading state when analysis is pending but not yet available
  if (!analysis && pendingAnalysis) {
    return (
      <div className="flex flex-col h-full p-4">
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center max-w-md">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600 mx-auto mb-4"></div>
            <h3 className={`text-lg font-semibold mb-3 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              🛡️ Security Analysis in Progress
            </h3>
            <p className={`text-gray-600 dark:text-gray-400 mb-4`}>
              Your document is being analyzed for security vulnerabilities and threats.
            </p>
            <div className={`text-sm ${darkMode ? 'text-gray-500' : 'text-gray-500'} space-y-1`}>
              <p>🔍 Scanning for security patterns...</p>
              <p>📊 Analyzing threat vectors...</p>
              <p>🔒 Identifying potential vulnerabilities...</p>
            </div>
            <p className={`text-xs text-gray-400 dark:text-gray-600 mt-4`}>
              This usually takes 30-60 seconds. You'll be able to chat with the security analyst as soon as it's complete.
            </p>
          </div>
        </div>
      </div>
    )
  }

  // Show error state if neither analysis nor pendingAnalysis is available
  if (!analysis) {
    return (
      <div className="flex flex-col h-full p-4">
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center">
            <p className="text-gray-600 dark:text-gray-400">No analysis available</p>
          </div>
        </div>
      </div>
    )
  }

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  const sendMessage = async () => {
    if (!inputMessage.trim() || isLoading) return

    const userMessage: ChatMessage = {
      id: Date.now().toString(),
      session_id: analysis.analysis_id,
      role: 'user',
      content: inputMessage.trim(),
      timestamp: new Date().toISOString(),
      analysis_context: {
        components: analysis.components,
        findings: analysis.findings,
        threats: analysis.threats,
        summary: analysis.summary,
        detailed_risks: analysis.detailed_risks,
        gap_analysis: analysis.gap_analysis
      }
    }

    setMessages(prev => [...prev, userMessage])
    setInputMessage('')
    setIsLoading(true)

    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          message: inputMessage.trim(),
          analysis_context: userMessage.analysis_context,
          chat_history: messages.slice(-10) // Last 10 messages for context
        }),
      })

      if (!response.ok) {
        throw new Error('Failed to send message')
      }

      const data = await response.json()
      
      const assistantMessage: ChatMessage = {
        id: Date.now().toString(),
        session_id: analysis.analysis_id,
        role: 'assistant',
        content: data.response,
        timestamp: new Date().toISOString(),
        analysis_context: userMessage.analysis_context
      }

      setMessages(prev => [...prev, assistantMessage])
    } catch (error) {
      console.error('Chat error:', error)
      const errorMessage: ChatMessage = {
        id: Date.now().toString(),
        session_id: analysis.analysis_id,
        role: 'assistant',
        content: 'I apologize, but I encountered an error processing your request. Please check your internet connection and try again.',
        timestamp: new Date().toISOString()
      }
      setMessages(prev => [...prev, errorMessage])
    } finally {
      setIsLoading(false)
    }
  }

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  return (
    <div className="max-w-4xl mx-auto h-[calc(100vh-12rem)]">
      <div className="card h-full flex flex-col">
        <div className="card-header">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <ChatBubbleLeftRightIcon className="h-6 w-6 text-primary-600" />
              <div>
                <h3 className="text-lg font-medium text-gray-900">
                  Security Analysis Chat
                </h3>
                <p className="text-sm text-gray-500">
                  Ask questions about your security analysis results
                </p>
              </div>
            </div>
            
            <div className="flex items-center space-x-4">
              <div className="text-right">
                <div className="text-sm font-medium text-gray-900">
                  Analysis ID: {analysis.analysis_id.slice(-8)}
                </div>
                <div className="text-xs text-gray-500">
                  {formatToLocalDate(analysis.timestamp)}
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="flex-1 flex flex-col min-h-0">
          {/* Analysis Summary */}
          {messages.length === 0 && (
            <div className="bg-blue-50 border-b border-blue-200 p-4">
              <div className="flex items-start space-x-3">
                <DocumentTextIcon className="h-5 w-5 text-blue-600 mt-0.5" />
                <div className="flex-1">
                  <h4 className="text-sm font-medium text-blue-900 mb-1">
                    Analysis Summary
                  </h4>
                  <p className="text-sm text-blue-700 mb-2">
                    {typeof analysis.summary === 'string' ? analysis.summary : analysis.summary?.executive_summary || 'No summary available'}
                  </p>
                  <div className="flex space-x-4 text-xs text-blue-600 mb-3">
                    <span>{analysis.components.length} components</span>
                    <span>{analysis.findings.length} findings</span>
                    <span>{analysis.threats.length} threats</span>
                    <span>{(analysis.confidence_score * 100).toFixed(0)}% confidence</span>
                  </div>
                  
                  {/* Suggested Questions */}
                  <div className="mt-3">
                    <p className="text-xs font-medium text-blue-800 mb-2">Suggested Questions:</p>
                    <div className="space-y-1">
                      <button
                        onClick={() => setInputMessage("What are the most critical security findings I should address first?")}
                        className="block w-full text-left text-xs bg-blue-100 hover:bg-blue-200 text-blue-800 px-2 py-1 rounded transition-colors"
                      >
                        What are the most critical security findings I should address first?
                      </button>
                      <button
                        onClick={() => setInputMessage("Explain the top threats and how to mitigate them")}
                        className="block w-full text-left text-xs bg-blue-100 hover:bg-blue-200 text-blue-800 px-2 py-1 rounded transition-colors"
                      >
                        Explain the top threats and how to mitigate them
                      </button>
                      <button
                        onClick={() => setInputMessage("What security controls would you recommend for our system?")}
                        className="block w-full text-left text-xs bg-blue-100 hover:bg-blue-200 text-blue-800 px-2 py-1 rounded transition-colors"
                      >
                        What security controls would you recommend for our system?
                      </button>
                      {analysis.gap_analysis?.security_gaps && analysis.gap_analysis.security_gaps.length > 0 && (
                        <button
                          onClick={() => setInputMessage("How can I address the identified security gaps?")}
                          className="block w-full text-left text-xs bg-blue-100 hover:bg-blue-200 text-blue-800 px-2 py-1 rounded transition-colors"
                        >
                          How can I address the identified security gaps?
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {messages.map((message) => (
              <div
                key={message.id}
                className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div
                  className={`max-w-lg px-4 py-2 rounded-lg ${
                    message.role === 'user'
                      ? 'bg-primary-600 text-white'
                      : 'bg-gray-100 text-gray-900'
                  }`}
                >
                  <div className="text-sm whitespace-pre-wrap">
                    {message.content}
                  </div>
                  <div
                    className={`text-xs mt-1 ${
                      message.role === 'user' ? 'text-primary-200' : 'text-gray-500'
                    }`}
                  >
                    {formatToLocalTime(message.timestamp)}
                  </div>
                </div>
              </div>
            ))}
            
            {isLoading && (
              <div className="flex justify-start">
                <div className="bg-gray-100 text-gray-900 px-4 py-2 rounded-lg">
                  <div className="flex items-center space-x-2">
                    <div className="animate-pulse flex space-x-1">
                      <div className="h-2 w-2 bg-gray-400 rounded-full"></div>
                      <div className="h-2 w-2 bg-gray-400 rounded-full"></div>
                      <div className="h-2 w-2 bg-gray-400 rounded-full"></div>
                    </div>
                    <span className="text-sm">Thinking...</span>
                  </div>
                </div>
              </div>
            )}
            
            <div ref={messagesEndRef} />
          </div>

          {/* Input */}
          <div className="border-t border-gray-200 p-4">
            <div className="flex space-x-3">
              <input
                type="text"
                value={inputMessage}
                onChange={(e) => setInputMessage(e.target.value)}
                onKeyPress={handleKeyPress}
                placeholder="Ask about your security analysis..."
                className="flex-1 input"
                disabled={isLoading}
              />
              <button
                onClick={sendMessage}
                disabled={!inputMessage.trim() || isLoading}
                className="btn btn-primary disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <PaperAirplaneIcon className="h-5 w-5" />
              </button>
            </div>
            
            <div className="mt-2 text-xs text-gray-500">
              Press Enter to send, Shift+Enter for new line
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
