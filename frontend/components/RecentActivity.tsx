'use client'

import { ClockIcon, ShieldCheckIcon, DocumentTextIcon } from '@heroicons/react/24/outline'

interface RecentActivityProps {
  activities: Array<{
    id: string
    type: 'analysis' | 'upload' | 'chat'
    title: string
    timestamp: string
    status?: 'completed' | 'pending' | 'in-progress'
  }>
  darkMode?: boolean
}

export default function RecentActivity({ activities, darkMode = false }: RecentActivityProps) {
  const getActivityIcon = (type: string) => {
    switch (type) {
      case 'analysis':
        return <ShieldCheckIcon className="w-4 h-4" />
      case 'upload':
        return <DocumentTextIcon className="w-4 h-4" />
      case 'chat':
        return <ClockIcon className="w-4 h-4" />
      default:
        return <ClockIcon className="w-4 h-4" />
    }
  }

  const getStatusColor = (status?: string) => {
    switch (status) {
      case 'completed':
        return darkMode ? 'bg-green-900/50 text-green-400' : 'bg-green-100 text-green-600'
      case 'pending':
        return darkMode ? 'bg-yellow-900/50 text-yellow-400' : 'bg-yellow-100 text-yellow-600'
      case 'in-progress':
        return darkMode ? 'bg-blue-900/50 text-blue-400' : 'bg-blue-100 text-blue-600'
      default:
        return darkMode ? 'bg-gray-700 text-gray-400' : 'bg-gray-100 text-gray-600'
    }
  }

  if (activities.length === 0) {
    return (
      <div className={`p-6 rounded-xl ${darkMode ? 'bg-gray-800/50 border-gray-700/50' : 'bg-white/50 border-gray-200/50'} border backdrop-blur-sm`}>
        <h3 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'} mb-4`}>
          Recent Activity
        </h3>
        <div className={`text-center py-8 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
          <ClockIcon className="w-12 h-12 mx-auto mb-4 opacity-50" />
          <p>No recent activity</p>
          <p className="text-sm mt-2">Start by uploading a document to see activity here</p>
        </div>
      </div>
    )
  }

  return (
    <div className={`p-6 rounded-xl ${darkMode ? 'bg-gray-800/50 border-gray-700/50' : 'bg-white/50 border-gray-200/50'} border backdrop-blur-sm`}>
      <h3 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'} mb-4`}>
        Recent Activity
      </h3>
      <div className="space-y-3">
        {activities.slice(0, 5).map((activity) => (
          <div
            key={activity.id}
            className={`flex items-center gap-3 p-3 rounded-lg ${darkMode ? 'bg-gray-700/50' : 'bg-gray-50/50'} hover:bg-opacity-70 transition-colors`}
          >
            <div className={`p-2 rounded-lg ${darkMode ? 'bg-primary-900/50' : 'bg-primary-100'}`}>
              {getActivityIcon(activity.type)}
            </div>
            <div className="flex-1 min-w-0">
              <div className={`text-sm font-medium ${darkMode ? 'text-white' : 'text-gray-900'} truncate`}>
                {activity.title}
              </div>
              <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                {activity.timestamp}
              </div>
            </div>
            {activity.status && (
              <div className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(activity.status)}`}>
                {activity.status}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
