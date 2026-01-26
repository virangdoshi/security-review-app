'use client'

import { ChevronRightIcon, HomeIcon } from '@heroicons/react/24/outline'

interface BreadcrumbItem {
  label: string
  href?: string
  active?: boolean
}

interface BreadcrumbNavProps {
  items: BreadcrumbItem[]
  darkMode?: boolean
}

export default function BreadcrumbNav({ items, darkMode = false }: BreadcrumbNavProps) {
  return (
    <nav className={`flex items-center space-x-2 text-sm ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
      <a
        href="/"
        className={`flex items-center hover:text-primary-600 transition-colors ${
          darkMode ? 'hover:text-primary-400' : ''
        }`}
      >
        <HomeIcon className="w-4 h-4" />
      </a>
      {items.map((item, index) => (
        <div key={index} className="flex items-center space-x-2">
          <ChevronRightIcon className="w-4 h-4" />
          {item.href ? (
            <a
              href={item.href}
              className={`hover:text-primary-600 transition-colors ${
                item.active
                  ? darkMode
                    ? 'text-white font-medium'
                    : 'text-gray-900 font-medium'
                  : ''
              } ${darkMode ? 'hover:text-primary-400' : ''}`}
            >
              {item.label}
            </a>
          ) : (
            <span
              className={`${
                item.active
                  ? darkMode
                    ? 'text-white font-medium'
                    : 'text-gray-900 font-medium'
                  : ''
              }`}
            >
              {item.label}
            </span>
          )}
        </div>
      ))}
    </nav>
  )
}
