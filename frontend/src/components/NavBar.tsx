import { useState } from 'react'
import { SectionLink } from './SectionLink'
import type { SectionId } from '../navigation'

const LINKS: { to: SectionId; label: string }[] = [
  { to: 'districts', label: 'Districts' },
  { to: 'trends', label: 'Trends' },
  { to: 'know-dengue', label: 'Know dengue' },
  { to: 'how-it-works', label: 'How it works' },
]

function MenuIcon() {
  return (
    <svg width="24" height="24" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M4 6h16M4 12h16M4 18h16" />
    </svg>
  )
}

function CloseIcon() {
  return (
    <svg width="24" height="24" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M6 18L18 6M6 6l12 12" />
    </svg>
  )
}

export function NavBar() {
  const [open, setOpen] = useState(false)
  const close = () => setOpen(false)

  return (
    <header className="nav-wrap">
      <nav className="nav" aria-label="Main">
        <SectionLink to="top" className="brand" onNavigate={close}>
          <span aria-hidden="true">🦟</span> DengueWatch <span className="brand-accent">LK</span>
        </SectionLink>

        <div id="nav-links" className={`nav-links${open ? ' is-open' : ''}`}>
          {LINKS.map((link) => (
            <SectionLink key={link.to} to={link.to} onNavigate={close}>
              {link.label}
            </SectionLink>
          ))}
        </div>

        <div className="nav-actions">
          <button
            type="button"
            className="nav-toggle"
            aria-expanded={open}
            aria-controls="nav-links"
            aria-label={open ? 'Close menu' : 'Open menu'}
            onClick={() => setOpen((o) => !o)}
          >
            {open ? <CloseIcon /> : <MenuIcon />}
          </button>
        </div>
      </nav>
    </header>
  )
}