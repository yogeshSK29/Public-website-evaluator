import React, { useState } from 'react';
import { 
  ShieldCheck, 
  Sliders, 
  Info
} from 'lucide-react';
import UrlScannerInput from '../components/UrlScannerInput';

export default function ScannerPage({ onStartScan, isScanning }) {
  const [wcagLevel, setWcagLevel] = useState('AA');
  const [includeBestPractices, setIncludeBestPractices] = useState(true);

  const auditChecks = [
    { title: 'Images & Media', desc: 'Missing alt text, empty aria-labels, and video captions', level: 'A' },
    { title: 'Color Contrast', desc: 'Text contrast lower than 4.5:1 ratio against background', level: 'AA' },
    { title: 'Form Controls', desc: 'Unlabeled inputs, missing fieldset legends, missing error descriptions', level: 'A' },
    { title: 'Heading Hierarchy', desc: 'Skipped heading levels (e.g. h1 to h4) and empty headings', level: 'AA' },
    { title: 'Language & Meta', desc: 'Missing or invalid <html lang> attributes for screen readers', level: 'A' },
    { title: 'Keyboard Accessibility', desc: 'Focus trap detection, missing tabindex, keyboard nav hurdles', level: 'A' },
  ];

  return (
    <div className="space-y-6 max-w-5xl">
      {/* Page Header */}
      <div>
        <h1 className="page-title">
          Website Accessibility Scanner
        </h1>
        <p className="section-desc mt-1">
          Automated WCAG 2.2 compliance evaluation for public websites, educational portals, and government platforms.
        </p>
      </div>

      {/* Main Scanner Input Box */}
      <UrlScannerInput
        onScan={(url) => onStartScan && onStartScan(url, wcagLevel)}
        isScanning={isScanning}
      />

      {/* Audit Configuration Settings Card */}
      <div className="card">
        <div className="card-header">
          <div className="flex items-center gap-2">
            <Sliders className="w-4 h-4 text-forest" strokeWidth={1.8} aria-hidden="true" />
            <h2 className="section-title">
              Evaluation Parameters
            </h2>
          </div>
          <span className="badge badge-neutral">
            Automated via axe-core 4.10
          </span>
        </div>

        <div className="card-body">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {/* Option 1: Standard Compliance Level */}
            <div>
              <label className="block text-2xs font-semibold uppercase tracking-wider text-ink-muted mb-2">
                Target Compliance Standard
              </label>
              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => setWcagLevel('A')}
                  className={`p-3 rounded-md border text-left transition-colors ${
                    wcagLevel === 'A'
                      ? 'border-forest bg-forest-50/40 ring-1 ring-forest'
                      : 'border-line bg-paper hover:bg-sand/40'
                  }`}
                >
                  <div className="font-semibold text-xs text-ink">Level A</div>
                  <div className="text-2xs text-ink-muted mt-0.5">Essential baseline requirements</div>
                </button>

                <button
                  type="button"
                  onClick={() => setWcagLevel('AA')}
                  className={`p-3 rounded-md border text-left transition-colors ${
                    wcagLevel === 'AA'
                      ? 'border-forest bg-forest-50/40 ring-1 ring-forest'
                      : 'border-line bg-paper hover:bg-sand/40'
                  }`}
                >
                  <div className="font-semibold text-xs text-ink">Level AA (Standard)</div>
                  <div className="text-2xs text-ink-muted mt-0.5">Recommended public benchmark</div>
                </button>
              </div>
            </div>

            {/* Option 2: Best Practice Recommendations */}
            <div>
              <label className="block text-2xs font-semibold uppercase tracking-wider text-ink-muted mb-2">
                Auditing Scope
              </label>
              <div className="p-3.5 rounded-md border border-line bg-canvas flex items-center justify-between">
                <div>
                  <span className="text-xs font-semibold text-ink block">Include Best Practice Rules</span>
                  <span className="text-2xs text-ink-muted">Flags non-breaking usability enhancements</span>
                </div>
                <input
                  type="checkbox"
                  checked={includeBestPractices}
                  onChange={(e) => setIncludeBestPractices(e.target.checked)}
                  className="w-4 h-4 rounded text-forest focus:ring-forest border-line"
                />
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Rules Inspected Grid */}
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="section-title flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-forest" strokeWidth={1.8} aria-hidden="true" />
              Accessibility Checks Performed During Audit
            </h2>
            <p className="section-desc">
              The scanner evaluates the live rendered DOM tree against the following automated criteria:
            </p>
          </div>
        </div>

        <div className="card-body">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3.5">
            {auditChecks.map((check, idx) => (
              <div key={idx} className="p-3.5 rounded-md border border-line-soft bg-canvas">
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-xs font-semibold text-ink">{check.title}</span>
                  <span className="badge badge-neutral text-2xs">
                    Level {check.level}
                  </span>
                </div>
                <p className="text-2xs text-ink-muted leading-relaxed">{check.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Security & Compliance Notice */}
      <div className="alert bg-sand/60 border-line text-ink-soft">
        <Info className="w-4 h-4 text-ink-muted mt-0.5 flex-shrink-0" />
        <p className="text-xs leading-relaxed">
          <strong className="text-ink font-semibold">Security Policy:</strong> The evaluation engine operates headless in an isolated sandbox. Private network addresses, loopback hosts, and internal subnets are blocked by default to prevent SSRF (Server-Side Request Forgery).
        </p>
      </div>
    </div>
  );
}
