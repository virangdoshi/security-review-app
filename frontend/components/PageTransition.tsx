'use client'

import { useState, useEffect } from 'react'

interface PageTransitionProps {
  children: React.ReactNode
  isEntering?: boolean
}

export default function PageTransition({ children, isEntering = false }: PageTransitionProps) {
  const [mounted, setMounted] = useState(false)
  const [isVisible, setIsVisible] = useState(false)

  useEffect(() => {
    setMounted(true)
    if (isEntering) {
      const timer = setTimeout(() => setIsVisible(true), 50)
      return () => clearTimeout(timer)
    } else {
      setIsVisible(true)
    }
  }, [isEntering])

  if (!mounted) return null

  return (
    <div
      className={`transition-all duration-500 ease-out ${
        isEntering
          ? isVisible
            ? 'opacity-100 translate-y-0'
            : 'opacity-0 translate-y-4'
          : 'opacity-100 translate-y-0'
      }`}
    >
      {children}
    </div>
  )
}
