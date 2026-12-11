import { useEffect, useState } from 'react'
import { NavBar } from './components/NavBar'
import { Hero } from './components/Hero'
import { Districts } from './components/Districts'
import { loadJson } from './data'
import { scrollToSection, sectionFromPath } from './navigation'
import type { DistrictLatest, Meta } from './types'

type State =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; latest: DistrictLatest[]; meta: Meta }

export default function App() {
  const [state, setState] = useState<State>({ status: 'loading' })

  useEffect(() => {
    Promise.all([loadJson<DistrictLatest[]>('data/latest.json'), loadJson<Meta>('data/meta.json')])
      .then(([latest, meta]) => setState({ status: 'ready', latest, meta }))
      .catch((err: unknown) =>
        setState({ status: 'error', message: err instanceof Error ? err.message : String(err) }),
      )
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
            <Districts latest={state.latest} meta={state.meta} />
          </>
        )}
      </main>
    </>
  )
}