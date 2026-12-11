import type { CSSProperties } from 'react'
import type { DistrictLatest, Meta } from '../types'
import { formatNumber, formatTimestamp, formatWeek } from '../format'
import { SriLankaMap } from './SriLankaMap'
import { SectionLink } from './SectionLink'

interface OrbitCard {
  value: string
  label: string
  high?: boolean
}

export function Hero({ latest, meta }: { latest: DistrictLatest[]; meta: Meta }) {
  const high = latest.filter((d) => d.risk_level === 'High')
  const cases = latest.reduce((sum, d) => sum + d.cases, 0)
  const top = [...high].sort((a, b) => (b.cases_2w_avg ?? 0) - (a.cases_2w_avg ?? 0))[0]

  const cards: OrbitCard[] = [
    { value: `${high.length} of ${latest.length}`, label: 'districts at High risk', high: true },
    { value: formatNumber(cases), label: 'cases in the latest week' },
  ]
  if (top) {
    cards.push({
      value: top.district,
      label: `highest: ${formatNumber(top.cases_2w_avg ?? top.cases)} cases a week (2-week average)`,
    })
  }
  cards.push({ value: 'Since 2010', label: 'weekly records for all 25 districts' })

  return (
    <section className="hero" id="top">
      <p className="eyebrow">
        <span className="live-dot" aria-hidden="true" />
        Latest official data: {formatWeek(meta.latest_week_start, meta.latest_week_end)}
      </p>

      <h1 className="hero-title">
        Dengue risk,
        <br />
        <em>district by district.</em>
      </h1>

      <p className="hero-lead">
        Every week, DengueWatch LK reads Sri Lanka&apos;s official dengue reports and compares each
        district with its own normal for that time of year, so you can see where cases are unusually
        high.
      </p>
      <p className="hero-note">
        Figures come from the most recent official weekly report available. Site updated{' '}
        {formatTimestamp(meta.generated_at)}.
      </p>

      <div className="hero-actions">
        <SectionLink to="districts" className="btn btn-dark">
          See your district →
        </SectionLink>
        <SectionLink to="how-it-works" className="btn btn-light">
          How it works
        </SectionLink>
      </div>

      <p className="map-label">
        <span>Risk map · latest week</span>
      </p>

      <div className="hero-stage">
        <div className="orbit-ring" aria-hidden="true" />
        <SriLankaMap districts={latest} />
        <ul className="orbit" aria-label="Latest week at a glance">
          {cards.map((card, i) => (
            <li
              key={card.label}
              className="orbit-slot"
              style={{ '--angle': `${45 + i * 90}deg` } as CSSProperties}
            >
              <div className="orbit-counter">
                <div className={`orbit-card${card.high ? ' orbit-card-high' : ''}`}>
                  <strong>{card.value}</strong>
                  <span>{card.label}</span>
                </div>
              </div>
            </li>
          ))}
        </ul>
      </div>

      <ul className="legend" aria-label="Risk levels">
        <li>
          <span className="swatch fill-high" aria-hidden="true" /> <b>High</b>: well above normal for 2+ weeks
        </li>
        <li>
          <span className="swatch fill-watch" aria-hidden="true" /> <b>Watch</b>: above normal
        </li>
        <li>
          <span className="swatch fill-low" aria-hidden="true" /> <b>Low</b>: normal or below
        </li>
      </ul>
    </section>
  )
}