import { useEffect, useState } from 'react'
import { NavBar } from './components/NavBar'
import { Hero } from './components/Hero'
import { loadJson } from './data'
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

  return (
    <>
      <NavBar />
      <main>
        {state.status === 'loading' && <p className="status">Loading the latest data…</p>}
        {state.status === 'error' && (
          <p className="status error">Sorry, the data could not be loaded: {state.message}</p>
        )}
        {state.status === 'ready' && <Hero latest={state.latest} meta={state.meta} />}
      </main>
    </>
  )
}