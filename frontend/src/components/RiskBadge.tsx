import type { RiskLevel } from '../types'
import { levelClass } from '../format'

const ICON: Record<RiskLevel, string> = {
  High: '▲',
  Watch: '◆',
  Low: '●',
  'Insufficient history': '○',
}

export function RiskBadge({ level }: { level: RiskLevel }) {
  const label = level === 'Insufficient history' ? 'Not enough history' : level
  return (
    <span className={`badge badge-${levelClass(level)}`}>
      <span aria-hidden="true">{ICON[level]}</span> {label}
    </span>
  )
}