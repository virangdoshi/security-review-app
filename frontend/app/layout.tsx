import './globals.css'
import type { Metadata } from 'next'
import { Inter } from 'next/font/google'
import { Suspense } from 'react'
import { DarkModeProvider } from '@/contexts/DarkModeContext'
import NavigationProvider from '@/contexts/NavigationContext'
import ErrorBoundary from '@/components/ErrorBoundary'
import StackAiEmbed from '@/components/StackAiEmbed'

const inter = Inter({ subsets: ['latin'] })

export const metadata: Metadata = {
  title: 'Security Design Review Assistant',
  description: 'AI-powered automated security architecture review system',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <body className={inter.className}>
        <DarkModeProvider>
          <NavigationProvider>
            <ErrorBoundary>
              <Suspense fallback={
                <div className="min-h-screen bg-gray-50 dark:bg-gray-900 flex items-center justify-center">
                  <div className="text-center">
                    <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600 mx-auto mb-4"></div>
                    <p className="text-gray-600 dark:text-gray-400">Loading Security Review Assistant...</p>
                  </div>
                </div>
              }>
                {children}
              </Suspense>
              <StackAiEmbed />
            </ErrorBoundary>
          </NavigationProvider>
        </DarkModeProvider>
      </body>
    </html>
  )
}
