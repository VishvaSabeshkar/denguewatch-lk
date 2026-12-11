import type { RiskLevel } from './types'

// "2026-09-21" -> a local date (avoids time-zone shifts that new Date("2026-09-21") can cause)
export function parseDate(iso: string): Date {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  return new Date(y, m - 1, d)
}

const dayMonth = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short' })
const fullDate = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
const number = new Intl.NumberFormat('en-US')

// "21 Sept – 27 Sept 2026"
export function formatWeek(start: string, end: string): string {
  return `${dayMonth.format(parseDate(start))} – ${fullDate.format(parseDate(end))}`
}

// For timestamps such as generated_at, which include a time zone
export function formatTimestamp(iso: string): string {
  return fullDate.format(new Date(iso))
}

export function formatNumber(n: number): string {
  return number.format(Math.round(n))
}

// CSS class suffix for a risk level: "high", "watch", "low" or "none"
export function levelClass(level: RiskLevel): string {
  if (level === 'High') return 'high'
  if (level === 'Watch') return 'watch'
  if (level === 'Low') return 'low'
  return 'none'
}