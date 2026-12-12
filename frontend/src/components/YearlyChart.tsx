import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { YearlyRow } from '../types'
import { formatNumber } from '../format'

// Chart shapes can't read CSS variables, so the palette is repeated here
const COLORS = {
  bar: '#ffcf99',
  peak: '#f62440',
  grid: '#f1e6d8',
  axis: '#6b5a50',
}

const compact = new Intl.NumberFormat('en-US', { notation: 'compact' })

interface TipProps {
  active?: boolean
  payload?: ReadonlyArray<{ payload?: YearlyRow }>
  partialYear?: number | null
}

function YearTooltip({ active, payload, partialYear }: TipProps) {
  const row = payload?.[0]?.payload
  if (!active || !row) return null
  return (
    <div className="chart-tip">
      <strong>
        {row.year}
        {row.year === partialYear ? ' (so far)' : ''}
      </strong>
      <span>{formatNumber(row.cases)} cases</span>
      <span>{row.pct_high}% of district-weeks at High risk</span>
    </div>
  )
}

interface Props {
  rows: YearlyRow[]
  peakYear: number | null
  partialYear: number | null
}

export function YearlyChart({ rows, peakYear, partialYear }: Props) {
  return (
    <div className="chart-box" role="img" aria-label="Dengue cases reported in Sri Lanka each year since 2015">
      <ResponsiveContainer width="100%" height={320}>
        <BarChart data={rows} margin={{ top: 8, right: 16, bottom: 0, left: 8 }}>
          <CartesianGrid stroke={COLORS.grid} vertical={false} />
          <XAxis
            dataKey="year"
            tick={{ fill: COLORS.axis, fontSize: 12 }}
            tickLine={false}
            axisLine={{ stroke: COLORS.grid }}
          />
          <YAxis
            tickFormatter={(v: number) => compact.format(v)}
            tick={{ fill: COLORS.axis, fontSize: 12 }}
            tickLine={false}
            axisLine={false}
            width={48}
          />
          <Tooltip
            content={<YearTooltip partialYear={partialYear} />}
            cursor={{ fill: 'rgba(255, 229, 191, 0.4)' }}
          />
          <Bar dataKey="cases" radius={[6, 6, 0, 0]} isAnimationActive={false}>
            {rows.map((r) => (
              <Cell
                key={r.year}
                fill={r.year === peakYear ? COLORS.peak : COLORS.bar}
                fillOpacity={r.year === partialYear ? 0.55 : 1}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}