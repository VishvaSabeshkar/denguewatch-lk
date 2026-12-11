import type { ReactNode } from 'react'

interface Props {
  eyebrow: string
  title: ReactNode
  intro?: ReactNode
  center?: boolean
}

export function SectionHeading({ eyebrow, title, intro, center = false }: Props) {
  return (
    <div className={`section-heading${center ? ' is-center' : ''}`}>
      <p className="section-eyebrow">
        <span className="eyebrow-dot" aria-hidden="true" />
        {eyebrow}
      </p>
      <h2>{title}</h2>
      {intro && <p className="section-intro">{intro}</p>}
    </div>
  )
}