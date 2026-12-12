import type { Meta } from '../types'
import { SectionLink } from './SectionLink'

const AUTHOR = 'Sabeshkar S R'
const GITHUB_URL = 'https://github.com/YOUR-GITHUB-USERNAME/denguewatch-lk'
const LINKEDIN_URL = 'https://www.linkedin.com/in/YOUR-LINKEDIN-ID'

// Required credit for the district map (ODbL licence)
const MAP_SOURCE = {
  name: 'District boundaries: geoBoundaries / © OpenStreetMap contributors (ODbL 1.0)',
  url: 'https://www.geoboundaries.org',
}

const DEFAULT_DISCLAIMER = 'Risk signal from provisional weekly reports. Not a medical forecast.'

export function Footer({ meta }: { meta: Meta | null }) {
  const sources = [...(meta?.sources ?? []), MAP_SOURCE]
  const year = new Date().getFullYear()

  return (
    <footer className="footer">
      <div className="footer-inner">
        <div className="footer-brand">
          <SectionLink to="top" className="brand">
            <span aria-hidden="true">🦟</span> DengueWatch <span className="brand-accent">LK</span>
          </SectionLink>
          <p>Weekly dengue risk for every district in Sri Lanka, built from official reports.</p>
          <p className="footer-disclaimer">
            {meta?.disclaimer ?? DEFAULT_DISCLAIMER} This website does not give medical advice. If you
            feel unwell, see a doctor.
          </p>
        </div>

        <div>
          <h2 className="footer-title">Data sources</h2>
          <ul className="footer-list">
            {sources.map((s) => (
              <li key={s.url}>
                <a href={s.url} target="_blank" rel="noopener noreferrer">
                  {s.name}
                </a>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="footer-bottom">
        <span>
          © {year} {AUTHOR}
        </span>
        <SectionLink to="top">Back to top ↑</SectionLink>
      </div>
    </footer>
  )
}