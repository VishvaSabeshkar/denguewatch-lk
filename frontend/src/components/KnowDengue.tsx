import { SectionHeading } from './SectionHeading'

const SOURCES = [
  {
    name: 'World Health Organization: Dengue and severe dengue',
    url: 'https://www.who.int/news-room/fact-sheets/detail/dengue-and-severe-dengue',
  },
  {
    name: 'Epidemiology Unit, Ministry of Health Sri Lanka: Dengue fact sheet',
    url: 'https://www.epid.gov.lk/storage/post/pdfs/en_6887cbc5daa14_Dengue_UPDATED.pdf',
  },
]

const SYMPTOMS = [
  'High fever (around 40 °C)',
  'Severe headache',
  'Pain behind the eyes',
  'Muscle and joint pain',
  'Nausea or vomiting',
  'Swollen glands',
  'Rash',
]

const WARNING_SIGNS = [
  'Severe stomach pain',
  'Vomiting that keeps coming back',
  'Fast breathing',
  'Bleeding gums or nose',
  'Blood in vomit or stool',
  'Tiredness or restlessness',
  'Extreme thirst',
  'Pale, cold skin',
  'Weakness',
]

const PREVENTION = [
  {
    icon: '🪣',
    title: 'Empty standing water',
    text: 'Remove anything that collects rainwater: old tyres, coconut shells, cups, flower-pot plates, blocked gutters.',
  },
  {
    icon: '🧽',
    title: 'Clean water containers weekly',
    text: 'Cover, empty and scrub water storage containers every week.',
  },
  {
    icon: '☀️',
    title: 'Watch out in the daytime',
    text: 'The mosquitoes that spread dengue bite during the day, not only at night.',
  },
  {
    icon: '👕',
    title: 'Cover up',
    text: 'Wear clothes that cover as much of your arms and legs as possible.',
  },
  {
    icon: '🧴',
    title: 'Use repellent',
    text: 'Choose one containing DEET, picaridin or IR3535, and follow the label.',
  },
  {
    icon: '🪟',
    title: 'Screens and nets',
    text: 'Use window screens, and a mosquito net if you sleep during the day.',
  },
]

export function KnowDengue() {
  return (
    <section id="know-dengue" className="section">
      <SectionHeading
        center
        eyebrow="Know dengue"
        title={
          <>
            Know the signs, <em className="marker">stay safe.</em>
          </>
        }
        intro="Dengue spreads through the bite of infected Aedes mosquitoes. Most people recover in one to two weeks, but some become seriously ill, so it helps to know what to look for."
      />

      <div className="know-grid">
        <article className="info-card">
          <span className="info-icon" aria-hidden="true">
            🦟
          </span>
          <h3>How it spreads</h3>
          <p>
            Infected <em>Aedes</em> mosquitoes pass the virus on when they bite. They are active during
            the day and breed in still water around homes, schools and workplaces.
          </p>
        </article>

        <article className="info-card">
          <span className="info-icon" aria-hidden="true">
            🤒
          </span>
          <h3>Common symptoms</h3>
          <p>Usually start 4–10 days after the bite and last 2–7 days. Many people have mild or no symptoms.</p>
          <ul className="dot-list">
            {SYMPTOMS.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ul>
        </article>

        <article className="info-card">
          <span className="info-icon" aria-hidden="true">
            💊
          </span>
          <h3>If you have a fever</h3>
          <ul className="dot-list">
            <li>See a doctor, especially for children, pregnant women and older people.</li>
            <li>
              For fever and pain, take <strong>paracetamol only</strong>.
            </li>
            <li>
              <strong>Avoid</strong> ibuprofen, aspirin, diclofenac and mefenamic acid: they can cause
              bleeding.
            </li>
            <li>Rest and drink plenty of fluids.</li>
          </ul>
        </article>
      </div>

      <div className="warning-callout" role="note" aria-labelledby="warning-title">
        <div className="warning-head">
          <span className="warning-icon" aria-hidden="true">
            !
          </span>
          <div>
            <h3 id="warning-title">Warning signs: get medical care immediately</h3>
            <p>
              They often appear around days 3–7, <strong>as the fever goes down</strong>. A falling fever
              does not mean you are recovering.
            </p>
          </div>
        </div>
        <ul className="warning-list">
          {WARNING_SIGNS.map((s) => (
            <li key={s}>{s}</li>
          ))}
        </ul>
      </div>

      <h3 className="subhead">How to protect yourself</h3>
      <div className="prevent-grid">
        {PREVENTION.map((p) => (
          <article key={p.title} className="prevent-card">
            <span className="prevent-icon" aria-hidden="true">
              {p.icon}
            </span>
            <div>
              <h4>{p.title}</h4>
              <p>{p.text}</p>
            </div>
          </article>
        ))}
      </div>

      <p className="sources">
        Sources:{' '}
        {SOURCES.map((s, i) => (
          <span key={s.url}>
            {i > 0 && ' · '}
            <a href={s.url} target="_blank" rel="noopener noreferrer">
              {s.name}
            </a>
          </span>
        ))}
        . General information only, not medical advice. If you feel unwell, see a doctor.
      </p>
    </section>
  )
}