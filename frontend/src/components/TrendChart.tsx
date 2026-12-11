import { useMemo } from 'react'
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { HistoryRow, RiskLevel } from '../types'
import { utcDay } from '../dataQuality'
import { formatCount, formatNumber } from '../format'

const DAY = 24 * 60 * 60 * 1000

// Chart shapes can't read CSS variables, so the palette is repeated here
const COLORS = {
  band: '#ffe5bf',
  avg: '#f62440',
  cases: '#b9a597',
  grid: '#f1e6d8',
  axis: '#6b5a50',
}

interface Point {
  t: number // week start, ms (UTC)
  cases: number | null
  avg: number | null
  band: [number, number] | null // normal range: [median, 75th percentile]
  level: RiskLevel | null
}

// One point per reported week; an empty point where weeks are missing, so the line breaks there
function buildSeries(rows: HistoryRow[]): Point[] {
  const sorted = [...rows].sort((a, b) => a.week_start.localeCompare(b.week_start))
  const points: Point[] = []
  let prev: number | null = null

  for (const r of sorted) {
    const t = utcDay(r.week_start)
    if (prev !== null && t - prev > 8 * DAY) {
      points.push({ t: prev + 7 * DAY, cases: null, avg: null, band: null, level: null })
    }
    points.push({
      t,
      cases: r.cases,
      avg: r.cases_2w_avg,
      band:
        r.baseline_median !== null && r.baseline_p75 !== null
          ? [r.baseline_median, r.baseline_p75]
          : null,
      level: r.risk_level,
    })
    prev = t
  }
  return points
}

const monthYear = new Intl.DateTimeFormat('en-GB', { month: 'short', year: 'numeric', timeZone: 'UTC' })
const fullDay = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  timeZone: 'UTC',
})

interface TipProps {
  active?: boolean
  payload?: ReadonlyArray<{ payload?: Point }>
}

function TrendTooltip({ active, payload }: TipProps) {
  const p = payload?.[0]?.payload
  if (!active || !p || p.cases === null) return null
  return (
    <div className="chart-tip">
      <strong>Week of {fullDay.format(new Date(p.t))}</strong>
      <span>Cases: {formatNumber(p.cases)}</span>
      {p.avg !== null && <span>2-week average: {formatCount(p.avg)}</span>}
      {p.band && (
        <span>
          Normal range: {formatCount(p.band[0])} – {formatCount(p.band[1])}
        </span>
      )}
      {p.level && <span>Level: {p.level}</span>}
    </div>
  )
}

interface Props {
  rows: HistoryRow[]
  label: string // description for screen readers
}

export function TrendChart({ rows, label }: Props) {
  const data = useMemo(() => buildSeries(rows), [rows])

  if (data.length === 0) {
    return <p className="chart-empty">No data for this district yet.</p>
  }

  return (
    <div className="chart-box" role="img" aria-label={label}>
      <ResponsiveContainer width="100%" height={360}>
        <ComposedChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
          <CartesianGrid stroke={COLORS.grid} vertical={false} />
          <XAxis
            dataKey="t"
            type="number"
            scale="time"
            domain={['dataMin', 'dataMax']}
            tickFormatter={(t: number) => monthYear.format(new Date(t))}
            tick={{ fill: COLORS.axis, fontSize: 12 }}
            tickLine={false}
            axisLine={{ stroke: COLORS.grid }}
            minTickGap={40}
          />
          <YAxis
            allowDecimals={false}
            tick={{ fill: COLORS.axis, fontSize: 12 }}
            tickLine={false}
            axisLine={false}
            width={44}
          />
          <Tooltip content={<TrendTooltip />} cursor={{ stroke: COLORS.axis, strokeDasharray: '3 3' }} />
          <Area
            dataKey="band"
            stroke="none"
            fill={COLORS.band}
            fillOpacity={0.9}
            activeDot={false}
            connectNulls={false}
            isAnimationActive={false}
          />
          <Line
            dataKey="cases"
            stroke={COLORS.cases}
            strokeWidth={1.5}
            dot={false}
            connectNulls={false}
            isAnimationActive={false}
          />
          <Line
            dataKey="avg"
            stroke={COLORS.avg}
            strokeWidth={2.5}
            dot={false}
            connectNulls={false}
            isAnimationActive={false}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  )
}