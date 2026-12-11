import { useMemo } from 'react'
import type { DistrictLatest, HistoryRow } from '../types'
import { formatCount, formatDay, formatNumber } from '../format'
import { SectionHeading } from './SectionHeading'
import { RiskBadge } from './RiskBadge'
import { TrendChart } from './TrendChart'

interface Props {
  latest: DistrictLatest[]
  history: HistoryRow[]
  selected: string | null
  onChange: (district: string) => void
}

function Stat({ value, label }: { value: string; label: string }) {
  return (
    <div className="trend-stat">
      <strong>{value}</strong>
      <span>{label}</span>
    </div>
  )
}

export function Trends({ latest, history, selected, onChange }: Props) {
  // Default: the High district with the largest 2-week average
  const fallback = useMemo(() => {
    const high = latest
      .filter((d) => d.risk_level === 'High')
      .sort((a, b) => (b.cases_2w_avg ?? 0) - (a.cases_2w_avg ?? 0))
    return high[0]?.district ?? latest[0]?.district ?? ''
  }, [latest])

  const current = selected ?? fallback
  const district = latest.find((d) => d.district === current)
  const names = useMemo(() => latest.map((d) => d.district).sort(), [latest])
  const rows = useMemo(() => history.filter((h) => h.district === current), [history, current])
  const peak = useMemo(
    () => rows.reduce<HistoryRow | null>((best, r) => (!best || r.cases > best.cases ? r : best), null),
    [rows],
  )

  return (
    <section id="trends" className="section">
      <SectionHeading
        center
        eyebrow="Trends"
        title={
          <>
            How has dengue <em className="marker">changed?</em>
          </>
        }
        intro="Pick a district to see the last three years, week by week, against its usual range for the season."
      />

      <div className="trend-controls">
        <label htmlFor="trend-district">District</label>
        <select
          id="trend-district"
          className="select"
          value={current}
          onChange={(e) => onChange(e.target.value)}
        >
          {names.map((name) => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </select>
        {district && <RiskBadge level={district.risk_level} />}
      </div>

      {district && (
        <div className="trend-stats">
          <Stat value={formatNumber(district.cases)} label="cases, latest week" />
          <Stat
            value={district.cases_2w_avg === null ? '–' : formatCount(district.cases_2w_avg)}
            label="2-week average"
          />
          <Stat
            value={district.baseline_median === null ? '–' : formatCount(district.baseline_median)}
            label="normal for the season"
          />
          <Stat
            value={peak ? formatNumber(peak.cases) : '–'}
            label={peak ? `3-year peak (week of ${formatDay(peak.week_start)})` : '3-year peak'}
          />
        </div>
      )}

      <div className="chart-card">
        {history.length === 0 ? (
          <p className="chart-empty">Loading the chart…</p>
        ) : (
          <TrendChart
            rows={rows}
            label={`Weekly dengue cases in ${current} over the last three years, with the 2-week average and the normal range for the season.`}
          />
        )}
        <ul className="chart-legend" aria-hidden="true">
          <li>
            <span className="lg lg-avg" /> 2-week average
          </li>
          <li>
            <span className="lg lg-cases" /> weekly cases
          </li>
          <li>
            <span className="lg lg-band" /> normal range for the season
          </li>
          <li>
            <span className="lg lg-gap" /> gap = week missing from official reports
          </li>
        </ul>
      </div>
    </section>
  )
}