import { useId, useState } from 'react'
import type { DistrictLatest, RiskLevel } from '../types'
import { levelClass } from '../format'
import { RiskBadge } from './RiskBadge'
import { DistrictCard } from './DistrictCard'

const VISIBLE = 3

const MEANING: Record<RiskLevel, string> = {
  High: 'well above normal for 2+ weeks',
  Watch: 'above normal',
  Low: 'normal or below',
  'Insufficient history': 'not enough past data to compare',
}

interface Props {
  level: RiskLevel
  districts: DistrictLatest[]
  onSelect?: (district: string) => void
}

export function DistrictGroup({ level, districts, onSelect }: Props) {
  const [open, setOpen] = useState(false)
  const gridId = useId()

  if (districts.length === 0) return null

  const first = districts.slice(0, VISIBLE)
  const rest = districts.slice(VISIBLE)
  const plural = (n: number) => (n === 1 ? '' : 's')

  return (
    <div className={`group group-${levelClass(level)}`}>
      <div className="group-head">
        <RiskBadge level={level} />
        <h3>
          {districts.length} district{plural(districts.length)}
        </h3>
        <p>{MEANING[level]}</p>
      </div>

      <div className="district-grid" id={gridId}>
        {first.map((d) => (
          <DistrictCard key={d.district} d={d} onSelect={onSelect} />
        ))}
        {open &&
          rest.map((d, i) => (
            <DistrictCard key={d.district} d={d} index={i} entering onSelect={onSelect} />
          ))}
      </div>

      {rest.length > 0 && (
        <button
          type="button"
          className="group-toggle"
          aria-expanded={open}
          aria-controls={gridId}
          onClick={() => setOpen((o) => !o)}
        >
          {open ? 'Show less' : `Show ${rest.length} more ${level} district${plural(rest.length)}`}
          <span className={`chevron${open ? ' is-open' : ''}`} aria-hidden="true">
            ▾
          </span>
        </button>
      )}
    </div>
  )
}