import { useEffect, useState } from 'react'
import { NavBar } from './components/NavBar'
import { Hero } from './components/Hero'
import { Districts } from './components/Districts'
import { Trends } from './components/Trends'
import { KnowDengue } from './components/KnowDengue'
import { Numbers } from './components/Numbers'
import { HowItWorks } from './components/HowItWorks'
import { Footer } from './components/Footer'
import { loadJson } from './data'
import { goToSection, scrollToSection, sectionFromPath } from './navigation'
import type { DistrictLatest, HistoryRow, Meta, YearlyRow } from './types'

type State =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; latest: DistrictLatest[]; meta: Meta }

export default function App() {
  const [state, setState] = useState<State>({ status: 'loading' })
  const [history, setHistory] = useState<HistoryRow[]>([])
  const [yearly, setYearly] = useState<YearlyRow[]>([])
  const [selected, setSelected] = useState<string | null>(null)

  // Main data first, so the page appears quickly
  useEffect(() => {
    Promise.all([loadJson<DistrictLatest[]>('data/latest.json'), loadJson<Meta>('data/meta.json')])
      .then(([latest, meta]) => setState({ status: 'ready', latest, meta }))
      .catch((err: unknown) =>
        setState({ status: 'error', message: err instanceof Error ? err.message : String(err) }),
      )
  }, [])

  // History is bigger; load it separately so the page appears quickly
  useEffect(() => {
    loadJson<HistoryRow[]>('data/history.json')
      .then(setHistory)
      .catch(() => setHistory([]))
  }, [])

  // Yearly totals for "Dengue in numbers"
  useEffect(() => {
    loadJson<YearlyRow[]>('data/yearly.json')
      .then(setYearly)
      .catch(() => setYearly([]))
  }, [])

  // Opened at /districts (etc.)? Jump there once the page has rendered.
  useEffect(() => {
    if (state.status !== 'ready') return
    const id = sectionFromPath(window.location.pathname)
    if (id && id !== 'top') requestAnimationFrame(() => scrollToSection(id, false))
  }, [state.status])

  // Browser Back / Forward: scroll to the section in the URL
  useEffect(() => {
    const onPopState = () => {
      const id = sectionFromPath(window.location.pathname)
      if (id) scrollToSection(id)
    }
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [])

  // "View trend" on a district card: pick it, then go to /trends
  function showTrend(district: string) {
    setSelected(district)
    goToSection('trends')
  }

  return (
    <>
      <NavBar />
      <main>
        {state.status === 'loading' && <p className="status">Loading the latest data…</p>}
        {state.status === 'error' && (
          <p className="status error">Sorry, the data could not be loaded: {state.message}</p>
        )}
        {state.status === 'ready' && (
          <>
            <Hero latest={state.latest} meta={state.meta} />
            <Districts latest={state.latest} meta={state.meta} onSelectDistrict={showTrend} />
            <Trends latest={state.latest} history={history} selected={selected} onChange={setSelected} />
            <KnowDengue />
            <Numbers yearly={yearly} meta={state.meta} />
            <HowItWorks />
          </>
        )}
      </main>
      <Footer meta={state.status === 'ready' ? state.meta : null} />
    </>
  )
}