// Clean URLs for one-page navigation: /districts instead of /#districts

export type SectionId = 'top' | 'districts' | 'trends' | 'know-dengue' | 'how-it-works'

const SECTION_IDS: readonly SectionId[] = ['top', 'districts', 'trends', 'know-dengue', 'how-it-works']

export function pathFor(id: SectionId): string {
  return id === 'top' ? '/' : `/${id}`
}

// "/districts" -> "districts"; "/" -> "top"; unknown paths -> null
export function sectionFromPath(pathname: string): SectionId | null {
  const slug = pathname.replace(/^\/+|\/+$/g, '')
  if (slug === '') return 'top'
  return (SECTION_IDS as readonly string[]).includes(slug) ? (slug as SectionId) : null
}

function scrollBehavior(smooth: boolean): ScrollBehavior {
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  return smooth && !reduceMotion ? 'smooth' : 'instant'
}

export function scrollToSection(id: SectionId, smooth = true): void {
  if (id === 'top') {
    window.scrollTo({ top: 0, behavior: scrollBehavior(smooth) })
    return
  }
  document.getElementById(id)?.scrollIntoView({ behavior: scrollBehavior(smooth), block: 'start' })
}

// Scroll to a section and show its clean URL in the address bar (no page reload)
export function goToSection(id: SectionId): void {
  scrollToSection(id)
  if (window.location.pathname !== pathFor(id)) {
    window.history.pushState({ section: id }, '', pathFor(id))
  }
}