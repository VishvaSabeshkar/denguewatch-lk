import { formatWeek } from '../format'

interface Props {
  weekStart: string
  weekEnd: string
}

export function FreshnessNotice({ weekStart, weekEnd }: Props) {
  return (
    <div className="data-pill">
      <p>
        <span aria-hidden="true">📅</span> Official data for{' '}
        <strong>{formatWeek(weekStart, weekEnd)}</strong> · updated as new reports are published
      </p>
    </div>
  )
}