import type { MouseEvent, ReactNode } from 'react'
import { goToSection, pathFor, type SectionId } from '../navigation'

interface Props {
  to: SectionId
  className?: string
  children: ReactNode
  onNavigate?: () => void
}

export function SectionLink({ to, className, children, onNavigate }: Props) {
  function handleClick(e: MouseEvent<HTMLAnchorElement>) {
    // Let the browser handle new-tab / new-window clicks normally
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
    e.preventDefault()
    goToSection(to)
    onNavigate?.()
  }

  return (
    <a href={pathFor(to)} className={className} onClick={handleClick}>
      {children}
    </a>
  )
}