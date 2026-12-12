import type { Meta, YearlyRow } from '../types'
import { formatDay, formatNumber } from '../format'
import { SectionHeading } from './SectionHeading'
import { YearlyChart } from './YearlyChart'

interface Props {
  yearly: YearlyRow[]
  meta: Meta
}

function Fact({ value, label, high = false }: { value: string; label: string; high?: boolean }) {
  return (
    <div className={`fact${high ? ' fact-high' : ''}`}>
      <strong>{value}</strong>
      <span>{label}</span>
    </div>
  )
}

export function Numbers({ yearly, meta }: Props) {
  // The current year is unfinished, so it is left out of "worst" and "quietest"
  const partialYear = Number(meta.latest_week_end.slice(0, 4))
  const fullYears = yearly.filter((r) => r.year !== partialYear)

  const peak = fullYears.reduce<YearlyRow | null>((best, r) => (!best || r.cases > best.cases ? r : best), null)
  const quiet = fullYears.reduce<YearlyRow | null>((low, r) => (!low || r.cases < low.cases ? r : low), null)
  const current = yearly.find((r) => r.year === partialYear) ?? null

  return (
    <section id="numbers" className="section">
      <SectionHeading
        center
        eyebrow="Dengue in numbers"
        title={
          <>
            A disease that <em className="marker">comes in waves.</em>
          </>
        }
        intro="Dengue cases reported in Sri Lanka's weekly reports, year by year since 2015."
      />

      {yearly.length === 0 ? (
        <p className="chart-empty">Loading…</p>
      ) : (
        <>
          <div className="fact-grid">
            {peak && (
              <Fact high value={formatNumber(peak.cases)} label={`cases in ${peak.year}, the worst year`} />
            )}
            {quiet && (
              <Fact value={formatNumber(quiet.cases)} label={`cases in ${quiet.year}, the quietest year`} />
            )}
            {peak && quiet && quiet.cases > 0 && (
              <Fact
                value={`${(peak.cases / quiet.cases).toFixed(1)}×`}
                label={`more cases in ${peak.year} than in ${quiet.year}`}
              />
            )}
            {current && (
              <Fact
                value={formatNumber(current.cases)}
                label={`cases in ${current.year} so far (to ${formatDay(meta.latest_week_end)})`}
              />
            )}
          </div>

          <div className="chart-card">
            <YearlyChart rows={yearly} peakYear={peak?.year ?? null} partialYear={partialYear} />
            <ul className="chart-legend" aria-hidden="true">
              <li>
                <span className="lg lg-bar-peak" /> worst year
              </li>
              <li>
                <span className="lg lg-bar" /> other years
              </li>
              <li>
                <span className="lg lg-bar-partial" /> {partialYear} so far
              </li>
            </ul>
          </div>

          <p className="sources">
            Totals from the weekly reports. Official yearly totals can be a little higher, because late
            reports are added afterwards.
          </p>
        </>
      )}
    </section>
  )
}