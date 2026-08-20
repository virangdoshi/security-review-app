import './globals.css'
import type { Metadata } from 'next'
import { Inter } from 'next/font/google'
import { Suspense } from 'react'
import { DarkModeProvider } from '@/contexts/DarkModeContext'
import NavigationProvider from '@/contexts/NavigationContext'
import ErrorBoundary from '@/components/ErrorBoundary'
import StackAiEmbedGate from '@/components/StackAiEmbedGate'
import CommandPaletteMount from '@/components/CommandPaletteMount'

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
    <html lang="en" className="dark">
      <body className={`${inter.className} bg-bg text-fg antialiased`}>
        <DarkModeProvider>
          <NavigationProvider>
            <ErrorBoundary>
              <Suspense
                fallback={
                  <div className="min-h-screen bg-bg flex items-center justify-center">
                    <div className="flex items-center gap-3 text-fg-muted text-sm">
                      <div className="w-3 h-3 rounded-full border-2 border-border border-t-accent animate-spin" />
                      Loading…
                    </div>
                  </div>
                }
              >
                {children}
              </Suspense>
              <CommandPaletteMount />
              <StackAiEmbedGate />
            </ErrorBoundary>
          </NavigationProvider>
        </DarkModeProvider>
      </body>
    </html>
  )
}
