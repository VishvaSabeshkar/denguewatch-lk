import type { HistoryRow } from './types'

const DAY = 24 * 60 * 60 * 1000

// "2026-09-21" -> milliseconds at midnight UTC (immune to the visitor's time zone)
export function utcDay(iso: string): number {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  return Date.UTC(y, m - 1, d)
}

function toIso(ms: number): string {
  return new Date(ms).toISOString().slice(0, 10)
}

// Whole days between a date and today
export function daysSince(iso: string, today: Date = new Date()): number {
  const todayUtc = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate())
  return Math.round((todayUtc - utcDay(iso)) / DAY)
}

export interface MissingPeriod {
  from: string // first missing day (ISO)
  to: string // last missing day (ISO)
}

// Weeks the source never provided: gaps of more than 8 days between consecutive reported weeks.
// Only looks at the last `lookbackDays`, so the notice stays about recent data.
export function findMissingPeriods(history: HistoryRow[], lookbackDays = 365): MissingPeriod[] {
  const weeks = [...new Set(history.map((h) => h.week_start))].sort()
  if (weeks.length < 2) return []

  const cutoff = utcDay(weeks[weeks.length - 1]) - lookbackDays * DAY
  const gaps: MissingPeriod[] = []
  for (let i = 1; i < weeks.length; i++) {
    const prev = utcDay(weeks[i - 1])
    const cur = utcDay(weeks[i])
    if (cur < cutoff) continue
    if ((cur - prev) / DAY > 8) {
      gaps.push({ from: toIso(prev + 7 * DAY), to: toIso(cur - DAY) })
    }
  }
  return gaps
}