import { useRef } from 'react'
import type { CSSProperties, PointerEvent } from 'react'
import type { DistrictLatest } from '../types'
import { formatCount, formatNumber, formatTimesNormal, levelClass } from '../format'
import { RiskBadge } from './RiskBadge'

interface Props {
  d: DistrictLatest
  index?: number // position among revealed cards (for a staggered fade-in)
  entering?: boolean // true for cards revealed by "Show more"
  onSelect?: (district: string) => void // "View trend" click
}

const MAX_TILT = 8 // degrees

export function DistrictCard({ d, index = 0, entering = false, onSelect }: Props) {
  const ref = useRef<HTMLElement>(null)

  // Tilt towards the mouse: -0.5..0.5 across the card -> -8..8 degrees
  function handleMove(e: PointerEvent<HTMLElement>) {
    const el = ref.current
    if (!el || e.pointerType !== 'mouse') return
    const box = el.getBoundingClientRect()
    const x = (e.clientX - box.left) / box.width - 0.5
    const y = (e.clientY - box.top) / box.height - 0.5
    el.style.setProperty('--ry', `${x * MAX_TILT * 2}deg`)
    el.style.setProperty('--rx', `${-y * MAX_TILT * 2}deg`)
    el.style.setProperty('--gx', `${(x + 0.5) * 100}%`)
    el.style.setProperty('--gy', `${(y + 0.5) * 100}%`)
  }

  function handleLeave() {
    const el = ref.current
    if (!el) return
    el.style.setProperty('--rx', '0deg')
    el.style.setProperty('--ry', '0deg')
  }

  return (
    <article
      ref={ref}
      onPointerMove={handleMove}
      onPointerLeave={handleLeave}
      className={`district-card card-${levelClass(d.risk_level)}${entering ? ' dc-enter' : ''}`}
      style={{ '--i': index } as CSSProperties}
    >
      <header className="dc-head">
        <div>
          <h4>{d.district}</h4>
          <p className="dc-province">{d.province} Province</p>
        </div>
        <RiskBadge level={d.risk_level} />
      </header>

      <div className="dc-stats">
        <div>
          <strong>{formatNumber(d.cases)}</strong>
          <span>cases, latest week</span>
        </div>
        <div>
          <strong>{d.cases_2w_avg === null ? '–' : formatCount(d.cases_2w_avg)}</strong>
          <span>2-week average</span>
        </div>
        <div>
          <strong>{d.baseline_median === null ? '–' : formatCount(d.baseline_median)}</strong>
          <span>normal for the season</span>
        </div>
      </div>

      <p className="dc-ratio">{formatTimesNormal(d.times_normal)}</p>
      {d.risk_reason && <p className="dc-reason">{d.risk_reason}</p>}

      {onSelect && (
        <button type="button" className="dc-link" onClick={() => onSelect(d.district)}>
          View trend →
        </button>
      )}
    </article>
  )
}