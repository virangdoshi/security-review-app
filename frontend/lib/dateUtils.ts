/**
 * Date utility functions for converting UTC timestamps to local timezone
 */

/**
 * Parse backend timestamps. API stores naive UTC ISO strings without a `Z`;
 * browsers otherwise treat those as local time and skew "ago" labels.
 */
export function parseUtcDate(dateString: string | Date): Date {
  if (dateString instanceof Date) return dateString
  const s = dateString.trim()
  if (!s) return new Date(NaN)
  if (/[zZ]$|[+-]\d{2}:?\d{2}$/.test(s)) return new Date(s)
  return new Date(`${s}Z`)
}

/**
 * Format a UTC date string to local timezone
 * @param dateString - ISO UTC date string or Date object
 * @param options - Formatting options
 * @returns Formatted date string in local timezone
 */
export function formatToLocalDate(
  dateString: string | Date,
  options?: Intl.DateTimeFormatOptions
): string {
  const date = parseUtcDate(dateString)

  const defaultOptions: Intl.DateTimeFormatOptions = {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone,
  }

  const mergedOptions = { ...defaultOptions, ...options }

  return date.toLocaleDateString('en-US', mergedOptions)
}

/**
 * Format a UTC date string to local time
 * @param dateString - ISO UTC date string or Date object
 * @param options - Formatting options
 * @returns Formatted time string in local timezone
 */
export function formatToLocalTime(
  dateString: string | Date,
  options?: Intl.DateTimeFormatOptions
): string {
  const date = parseUtcDate(dateString)

  const defaultOptions: Intl.DateTimeFormatOptions = {
    hour: '2-digit',
    minute: '2-digit',
    timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone,
  }

  const mergedOptions = { ...defaultOptions, ...options }

  return date.toLocaleTimeString('en-US', mergedOptions)
}

/**
 * Format a UTC date string to local date and time
 * @param dateString - ISO UTC date string or Date object
 * @param options - Formatting options
 * @returns Formatted date and time string in local timezone
 */
export function formatToLocalDateTime(
  dateString: string | Date,
  options?: Intl.DateTimeFormatOptions
): string {
  const date = parseUtcDate(dateString)

  const defaultOptions: Intl.DateTimeFormatOptions = {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone,
  }

  const mergedOptions = { ...defaultOptions, ...options }

  return date.toLocaleString('en-US', mergedOptions)
}

/**
 * Get relative time string from UTC timestamp (e.g., "2 hours ago", "3 days ago")
 * @param dateString - ISO UTC date string or Date object
 * @returns Relative time string
 */
export function getRelativeTime(dateString: string | Date): string {
  const date = parseUtcDate(dateString)
  const now = new Date()
  const diffMs = now.getTime() - date.getTime()
  if (Number.isNaN(diffMs)) return '—'
  // Clock skew / mis-parsed future timestamps: don't show negative "ago"
  if (diffMs < 0) return 'just now'
  const diffMins = Math.floor(diffMs / 60000)
  const diffHours = Math.floor(diffMins / 60)
  const diffDays = Math.floor(diffHours / 24)

  if (diffMins < 1) return 'just now'
  if (diffMins < 60) return `${diffMins} minute${diffMins !== 1 ? 's' : ''} ago`
  if (diffHours < 24) return `${diffHours} hour${diffHours !== 1 ? 's' : ''} ago`
  if (diffDays < 7) return `${diffDays} day${diffDays !== 1 ? 's' : ''} ago`

  return formatToLocalDate(date)
}

/**
 * Get user's timezone
 * @returns User's timezone string
 */
export function getUserTimezone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone
}

/**
 * Convert UTC date string to local Date object
 * @param dateString - ISO UTC date string
 * @returns Local Date object
 */
export function utcToLocalDate(dateString: string): Date {
  return parseUtcDate(dateString)
}
