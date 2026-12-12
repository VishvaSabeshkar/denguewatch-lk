import { SectionHeading } from './SectionHeading'

const STEPS = [
  {
    icon: '📄',
    title: 'Official reports',
    text: "Every week, Sri Lanka's Epidemiology Unit publishes dengue cases for each district. We collect them automatically, together with daily weather.",
  },
  {
    icon: '⚖️',
    title: 'Compared with normal',
    text: 'Each district is compared with its own usual level for the same time of year over the past five years, so big and small districts are judged fairly.',
  },
  {
    icon: '🔄',
    title: 'Always up to date',
    text: 'When a new report is published, the numbers, map and charts on this website refresh by themselves.',
  },
]

export function HowItWorks() {
  return (
    <section id="how-it-works" className="section">
      <SectionHeading
        center
        eyebrow="How it works"
        title={
          <>
            From official reports to <em className="marker">clear answers.</em>
          </>
        }
        intro="Three simple steps turn weekly government reports into the risk levels you see on this page."
      />

      <ol className="steps">
        {STEPS.map((step, i) => (
          <li key={step.title} className="step">
            <span className="step-num" aria-hidden="true">
              {String(i + 1).padStart(2, '0')}
            </span>
            <span className="step-icon" aria-hidden="true">
              {step.icon}
            </span>
            <h3>{step.title}</h3>
            <p>{step.text}</p>
          </li>
        ))}
      </ol>
    </section>
  )
}