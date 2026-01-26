'use client'

import { createContext, useContext, useState, useEffect, ReactNode } from 'react'
import { getDarkMode, setDarkMode as saveDarkMode } from '../services/settingsService'

interface DarkModeContextType {
  darkMode: boolean
  toggleDarkMode: () => Promise<void>
  setDarkMode: (darkMode: boolean) => Promise<void>
  isLoading: boolean
}

const DarkModeContext = createContext<DarkModeContextType | undefined>(undefined)

export function useDarkMode() {
  const context = useContext(DarkModeContext)
  if (!context) {
    throw new Error('useDarkMode must be used within a DarkModeProvider')
  }
  return context
}

interface DarkModeProviderProps {
  children: ReactNode
}

export function DarkModeProvider({ children }: DarkModeProviderProps) {
  const [darkMode, setDarkModeState] = useState(true)
  const [isLoading, setIsLoading] = useState(true)

  // Load dark mode setting on mount
  useEffect(() => {
    const loadDarkMode = async () => {
      try {
        const isDarkMode = await getDarkMode()
        setDarkModeState(isDarkMode)
        
        // Apply dark mode to document
        if (isDarkMode) {
          document.documentElement.classList.add('dark')
        } else {
          document.documentElement.classList.remove('dark')
        }
      } catch (error) {
        // Silently fail and use default (light mode)
        // Error is expected on first load before settings are saved
      } finally {
        setIsLoading(false)
      }
    }

    loadDarkMode()
  }, [])

  const toggleDarkMode = async () => {
    await setDarkMode(!darkMode)
  }

  const setDarkMode = async (newDarkMode: boolean) => {
    try {
      // Update state immediately for responsive UI
      setDarkModeState(newDarkMode)
      
      // Apply to document
      if (newDarkMode) {
        document.documentElement.classList.add('dark')
      } else {
        document.documentElement.classList.remove('dark')
      }
      
      // Save to backend and localStorage
      await saveDarkMode(newDarkMode)
    } catch (error) {
      // Revert on error
      setDarkModeState(!newDarkMode)
      if (!newDarkMode) {
        document.documentElement.classList.add('dark')
      } else {
        document.documentElement.classList.remove('dark')
      }
      // Log error for debugging but don't show to user
      if (process.env.NODE_ENV === 'development') {
        console.warn('Failed to save dark mode preference:', error)
      }
    }
  }

  return (
    <DarkModeContext.Provider value={{ darkMode, toggleDarkMode, setDarkMode, isLoading }}>
      {children}
    </DarkModeContext.Provider>
  )
}
