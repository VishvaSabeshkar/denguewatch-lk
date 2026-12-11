export type RiskLevel = 'High' | 'Watch' | 'Low' | 'Insufficient history'

export interface DistrictLatest {
  district: string
  province: string
  lat: number
  lon: number
  week_start: string
  week_end: string
  cases: number
  cases_2w_avg: number | null
  baseline_median: number | null
  baseline_p75: number | null
  times_normal: number | null
  risk_level: RiskLevel
  risk_reason: string | null
  rain_alarm: boolean
  rain_mm_week: number | null
}

export interface HistoryRow {
  district: string
  week_start: string
  cases: number
  cases_2w_avg: number | null
  baseline_median: number | null
  baseline_p75: number | null
  risk_level: RiskLevel
  rain_mm_week: number | null
}

export interface YearlyRow {
  year: number
  cases: number
  pct_high: number
  pct_watch: number
  pct_low: number
}

export interface Source {
  name: string
  url: string
}

export interface Meta {
  generated_at: string
  latest_week_start: string
  latest_week_end: string
  levels_latest_week: Record<string, number>
  history_rows: number
  yearly_rows: number
  method: string
  disclaimer: string
  sources: Source[]
}