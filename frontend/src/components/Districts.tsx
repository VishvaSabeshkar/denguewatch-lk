import { useMemo } from 'react'
import type { DistrictLatest, Meta, RiskLevel } from '../types'
import { SectionHeading } from './SectionHeading'
import { FreshnessNotice } from './FreshnessNotice'
import { DistrictGroup } from './DistrictGroup'

const ORDER: RiskLevel[] = ['High', 'Watch', 'Low', 'Insufficient history']

interface Props {
  latest: DistrictLatest[]
  meta: Meta
  onSelectDistrict: (district: string) => void
}

export function Districts({ latest, meta, onSelectDistrict }: Props) {
  // High -> Watch -> Low; within a level, the biggest 2-week average first
  const sorted = useMemo(
    () =>
      [...latest].sort(
        (a, b) =>
          ORDER.indexOf(a.risk_level) - ORDER.indexOf(b.risk_level) ||
          (b.cases_2w_avg ?? 0) - (a.cases_2w_avg ?? 0),
      ),
    [latest],
  )
  const groups = ORDER.map((level) => ({
    level,
    districts: sorted.filter((d) => d.risk_level === level),
  }))

  return (
    <section id="districts" className="section">
      <SectionHeading
        center
        eyebrow="Risk by district"
        title={
          <>
            Where is dengue <em className="marker">above normal?</em>
          </>
        }
        intro="See how every district compares with its usual level for this time of year."
      />

      <FreshnessNotice weekStart={meta.latest_week_start} weekEnd={meta.latest_week_end} />

      <div className="groups">
        {groups.map((g) => (
          <DistrictGroup
            key={g.level}
            level={g.level}
            districts={g.districts}
            onSelect={onSelectDistrict}
          />
        ))}
      </div>
    </section>
  )
}