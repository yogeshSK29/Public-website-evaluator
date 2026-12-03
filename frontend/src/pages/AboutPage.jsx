import React from 'react';
import PageHeader from '../components/PageHeader';

export default function AboutPage() {
  const principles = [
    {
      title: 'Perceivable',
      desc: 'Information and user interface components must be presentable to users in ways they can perceive — text alternatives for images, captions for multimedia, sufficient contrast.',
    },
    {
      title: 'Operable',
      desc: 'User interface components and navigation must be operable — full keyboard access, sufficient reading time, no seizure triggers, clear navigation landmarks.',
    },
    {
      title: 'Understandable',
      desc: 'Information and the operation of the interface must be understandable — readable text, predictable pages, input assistance and form error suggestions.',
    },
    {
      title: 'Robust',
      desc: 'Content must be robust enough to be interpreted reliably by a wide variety of user agents, including assistive technologies — semantic HTML and valid ARIA.',
    },
  ];

  const remediation = [
    {
      title: 'Plain-language impact',
      desc: 'Explains exactly which users — for example blind users with screen readers — are blocked by the violation.',
    },
    {
      title: 'Concrete code fixes',
      desc: 'Generates HTML/CSS examples showing corrected markup, such as adding labels or fixing ARIA attributes.',
    },
    {
      title: 'Step-by-step verification',
      desc: 'Provides developer instructions on how to manually test and confirm the fix using browser dev tools.',
    },
  ];

  const facts = [
    ['Evaluation standard', 'WCAG 2.2 (Level A & AA)'],
    ['Core engines', 'Playwright, axe-core, Gemini AI'],
    ['Primary beneficiaries', 'Screen reader, keyboard-only and low-vision users'],
  ];

  return (
    <div className="space-y-10 max-w-4xl mx-auto animate-fadeIn">
      <PageHeader
        eyebrow="About"
        title="Digital accessibility evaluation for public websites"
        description="An automated evaluation and AI-assisted remediation framework for public portals, government services, educational repositories and healthcare websites, aligned with the WCAG 2.2 Level A and AA international standards."
      />

      {/* Key facts */}
      <dl className="card grid grid-cols-1 sm:grid-cols-3 divide-y sm:divide-y-0 sm:divide-x divide-line-soft">
        {facts.map(([k, v]) => (
          <div key={k} className="px-5 sm:px-6 py-4">
            <dt className="eyebrow">{k}</dt>
            <dd className="text-[13px] font-medium text-ink mt-1.5">{v}</dd>
          </div>
        ))}
      </dl>

      {/* POUR principles */}
      <section className="space-y-4">
        <div>
          <h2 className="text-lg font-semibold tracking-tight text-ink">The four WCAG principles</h2>
          <p className="text-[13px] text-ink-muted mt-1">
            Every automated test performed by the engine maps back to one of the foundational POUR principles.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {principles.map((p, idx) => (
            <div key={p.title} className="card p-5">
              <div className="flex items-baseline gap-3 mb-2">
                <span className="text-xs font-semibold tabular-nums text-bronze-700">0{idx + 1}</span>
                <h3 className="text-[15px] font-semibold text-ink">{p.title}</h3>
              </div>
              <p className="text-[13px] text-ink-muted leading-relaxed">{p.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* AI remediation */}
      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="section-title">AI-assisted remediation with Google Gemini</h2>
            <p className="section-desc max-w-2xl">
              Traditional scanners flag errors without explaining how to correct them. AccessPulse sends sanitised DOM snippets to Google Gemini to provide:
            </p>
          </div>
        </div>
        <ol className="grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-line-soft">
          {remediation.map((r, i) => (
            <li key={r.title} className="px-5 sm:px-6 py-5">
              <div className="text-xs font-semibold text-forest mb-1">Step {i + 1}</div>
              <div className="text-[13px] font-semibold text-ink">{r.title}</div>
              <p className="text-xs text-ink-muted mt-1.5 leading-relaxed">{r.desc}</p>
            </li>
          ))}
        </ol>
      </section>

      {/* Scope note */}
      <section className="rounded-lg border border-line bg-sand px-5 sm:px-6 py-5">
        <h2 className="text-[13px] font-semibold text-ink">Automated auditing vs. comprehensive compliance review</h2>
        <p className="text-[13px] text-ink-soft leading-relaxed mt-2">
          Automated engines like axe-core typically evaluate approximately 30% to 57% of WCAG success criteria automatically — such as missing alternative text, colour contrast violations and unlabelled forms. Criteria involving contextual cognitive flow, reading comprehension and screen reader announcements require complementary expert evaluation. AccessPulse transparently identifies automated findings while establishing actionable remediation workflows toward full accessibility compliance.
        </p>
      </section>
    </div>
  );
}
