import React, { useState, useEffect } from 'react';
import {
  CheckCircle2,
  ExternalLink,
  ArrowLeft,
  Search,
  Copy,
  Check,
  Loader2,
  AlertCircle,
  FileDown,
  RefreshCw,
  Plus,
  X
} from 'lucide-react';
import {
  generateAiRecommendations,
  generateViolationRecommendation,
  downloadPdfReport
} from '../services/api';
import {
  SEVERITY,
  SEVERITY_ORDER,
  getSeverity,
  getScoreBand,
  formatScore,
  formatDate,
} from '../utils/severity';

const SeverityBadge = ({ severity }) => {
  const s = getSeverity(severity);
  return (
    <span className={`badge ${s.badge}`}>
      <span className={`dot ${s.dot}`} aria-hidden="true" />
      {s.label}
    </span>
  );
};

const RecSection = ({ label, children }) => (
  <div className="grid grid-cols-1 md:grid-cols-[180px_1fr] gap-1.5 md:gap-6 py-4 border-t border-line-soft first:border-t-0 first:pt-0">
    <div className="text-xs font-medium text-ink-muted pt-0.5">{label}</div>
    <div className="min-w-0">{children}</div>
  </div>
);

export default function ScanResultsView({ result: initialResult, onBack, onNewScan }) {
  const [result, setResult] = useState(initialResult);
  const [severityFilter, setSeverityFilter] = useState('all');
  const [searchTerm, setSearchTerm] = useState('');
  const [copiedId, setCopiedId] = useState(null);
  const [loadingAi, setLoadingAi] = useState(false);
  const [loadingViolationId, setLoadingViolationId] = useState(null);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [aiError, setAiError] = useState(null);

  useEffect(() => {
    setResult(initialResult);
    setSeverityFilter('all');
    setSearchTerm('');
    setAiError(null);
  }, [initialResult]);

  if (!result) return null;

  const handleDownloadPdf = async () => {
    if (!result?.id) return;
    setDownloadingPdf(true);
    try {
      await downloadPdfReport(result.id, result.domain || 'report');
    } catch (err) {
      setAiError(err.detail || 'Failed to download PDF report');
    } finally {
      setDownloadingPdf(false);
    }
  };

  const violations = result.violations || [];

  const filteredViolations = violations.filter((v) => {
    const matchesSeverity = severityFilter === 'all' || v.severity === severityFilter;
    const matchesSearch = 
      v.title.toLowerCase().includes(searchTerm.toLowerCase()) ||
      v.rule_id.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (v.description && v.description.toLowerCase().includes(searchTerm.toLowerCase()));
    return matchesSeverity && matchesSearch;
  });

  const handleCopyCode = (id, codeText) => {
    navigator.clipboard.writeText(codeText);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const handleGenerateAllAi = async () => {
    if (!result?.id) return;
    setLoadingAi(true);
    setAiError(null);
    try {
      const updated = await generateAiRecommendations(result.id);
      setResult(updated);
    } catch (err) {
      setAiError(err.detail || 'Could not generate recommendations');
    } finally {
      setLoadingAi(false);
    }
  };

  const handleGenerateSingleAi = async (violationId) => {
    setLoadingViolationId(violationId);
    try {
      const rec = await generateViolationRecommendation(violationId);
      setResult((prev) => ({
        ...prev,
        violations: prev.violations.map((v) =>
          v.id === violationId ? { ...v, ai_recommendation: rec } : v
        ),
      }));
    } catch (err) {
      setAiError(err.detail || 'Failed to generate recommendation for this violation');
    } finally {
      setLoadingViolationId(null);
    }
  };

  const failed = result.scan_status === 'failed';
  const score = Number(result.accessibility_score) || 0;
  const band = getScoreBand(score);
  const totalBySeverity = SEVERITY_ORDER.reduce((a, k) => a + (result[`${k}_count`] || 0), 0);

  const severityCells = [
    ...SEVERITY_ORDER.map((k) => ({ key: k, label: SEVERITY[k].label, value: result[`${k}_count`] ?? 0, dot: SEVERITY[k].dot })),
    { key: 'passed', label: 'Passed checks', value: result.passed_count ?? 0, dot: SEVERITY.passed.dot },
  ];

  const filterOptions = [
    { id: 'all', label: 'All', count: violations.length },
    ...SEVERITY_ORDER.map((k) => ({
      id: k,
      label: SEVERITY[k].label,
      count: violations.filter((v) => (v.severity || '').toLowerCase() === k).length,
    })),
  ];

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* Top bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <button onClick={onBack} className="btn btn-sm btn-ghost -ml-2.5 self-start">
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          <span>Back to dashboard</span>
        </button>

        <div className="flex flex-wrap items-center gap-2">
          <button onClick={handleDownloadPdf} disabled={downloadingPdf} className="btn btn-secondary">
            {downloadingPdf ? <Loader2 className="w-4 h-4 animate-spin" /> : <FileDown className="w-4 h-4 text-ink-muted" />}
            <span>{downloadingPdf ? 'Preparing PDF…' : 'Download PDF'}</span>
          </button>
          <button onClick={handleGenerateAllAi} disabled={loadingAi} className="btn btn-secondary">
            {loadingAi ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4 text-ink-muted" />}
            <span>{loadingAi ? 'Analysing…' : 'Refresh AI recommendations'}</span>
          </button>
          <button onClick={onNewScan} className="btn btn-primary">
            <Plus className="w-4 h-4" />
            <span>Scan another website</span>
          </button>
        </div>
      </div>

      {/* AI / action error */}
      {aiError && (
        <div role="alert" className="alert alert-warning justify-between">
          <div className="flex items-start gap-3">
            <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
            <span>{aiError}</span>
          </div>
          <button onClick={() => setAiError(null)} className="icon-btn w-7 h-7 -mr-1 -mt-0.5 text-serious-text" aria-label="Dismiss">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Failed scan banner */}
      {failed && (
        <div role="alert" className="rounded-lg border border-critical-line bg-critical-bg px-5 sm:px-6 py-5">
          <div className="flex items-center gap-2.5 font-semibold text-critical-text">
            <AlertCircle className="w-4 h-4 flex-shrink-0" />
            <span>Automated audit did not complete</span>
          </div>
          <p className="text-[13px] text-ink-soft leading-relaxed mt-2">
            {result.error_message || "The website took longer than expected to load completely or refused the automated browser connection."}
          </p>
          <div className="pt-4 flex flex-wrap gap-2">
            <button onClick={onNewScan} className="btn btn-primary">Try again</button>
            <button onClick={onBack} className="btn btn-secondary">Return to dashboard</button>
          </div>
        </div>
      )}

      {/* Summary */}
      <section className="card" aria-labelledby="report-title">
        <div className="grid grid-cols-1 lg:grid-cols-[1fr_300px]">
          {/* Site + scan details */}
          <div className="px-5 sm:px-7 py-6 min-w-0">
            <div className="eyebrow mb-2">Audit report</div>
            <h1 id="report-title" className="text-2xl font-semibold tracking-tight text-ink break-words">
              {result.domain || result.url}
            </h1>
            <a
              href={result.url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 mt-1.5 text-[13px] text-forest hover:underline underline-offset-2 max-w-full"
            >
              <span className="truncate">{result.url}</span>
              <ExternalLink className="w-3 h-3 flex-shrink-0" aria-hidden="true" />
            </a>

            <dl className="grid grid-cols-2 sm:grid-cols-4 gap-x-6 gap-y-4 mt-6 pt-5 border-t border-line-soft">
              <div>
                <dt className="eyebrow">Status</dt>
                <dd className="mt-1.5 text-[13px] font-medium">
                  {failed ? (
                    <span className="inline-flex items-center gap-1.5 text-critical-text"><span className="dot bg-critical" />Failed</span>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 text-passed-text"><span className="dot bg-passed" />Completed</span>
                  )}
                </dd>
              </div>
              <div>
                <dt className="eyebrow">Scanned</dt>
                <dd className="mt-1.5 text-[13px] font-medium text-ink">{formatDate(result.created_at, true)}</dd>
              </div>
              <div>
                <dt className="eyebrow">Standard</dt>
                <dd className="mt-1.5 text-[13px] font-medium text-ink">WCAG 2.2 AA</dd>
              </div>
              <div>
                <dt className="eyebrow">Report ID</dt>
                <dd className="mt-1.5 text-[13px] font-medium text-ink font-mono">#{result.id}</dd>
              </div>
            </dl>
          </div>

          {/* Score */}
          <div className="px-5 sm:px-7 py-6 border-t lg:border-t-0 lg:border-l border-line-soft bg-canvas/60 lg:rounded-r-lg flex flex-col justify-center">
            <div className="eyebrow">Accessibility score</div>
            <div className="flex items-baseline gap-1.5 mt-2">
              <span className={`text-5xl font-semibold tracking-tight tabular-nums ${failed ? 'text-ink-muted' : band.text}`}>
                {formatScore(score)}
              </span>
              <span className="text-base text-ink-faint font-medium">/ 100</span>
            </div>
            <div className="mt-4 h-1.5 bg-sand rounded-sm overflow-hidden" aria-hidden="true">
              <div className={`h-full ${failed ? 'bg-minor' : band.bar}`} style={{ width: `${Math.max(0, Math.min(100, score))}%` }} />
            </div>
            <div className="flex items-center justify-between mt-2 text-xs">
              <span className={`font-medium ${failed ? 'text-ink-muted' : band.text}`}>{failed ? 'Not rated' : band.label}</span>
              <span className="text-ink-muted">{result.total_violations} issues found</span>
            </div>
          </div>
        </div>

        {/* Severity breakdown */}
        <div className="border-t border-line-soft">
          {totalBySeverity > 0 && (
            <div className="flex h-1 w-full overflow-hidden" aria-hidden="true">
              {SEVERITY_ORDER.map((k) => {
                const v = result[`${k}_count`] || 0;
                return v > 0 ? (
                  <div key={k} style={{ width: `${(v / totalBySeverity) * 100}%`, backgroundColor: SEVERITY[k].hex }} />
                ) : null;
              })}
            </div>
          )}
          <dl className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6">
            <div className="px-5 sm:px-6 py-4 border-b sm:border-b lg:border-b-0 border-r border-line-soft">
              <dt className="text-xs text-ink-muted">Total issues</dt>
              <dd className="text-xl font-semibold tabular-nums text-ink mt-1">{result.total_violations}</dd>
            </div>
            {severityCells.map((c, i) => (
              <div
                key={c.key}
                className={`px-5 sm:px-6 py-4 border-line-soft ${i < severityCells.length - 1 ? 'lg:border-r' : ''} border-b lg:border-b-0 ${i % 2 === 0 ? '' : 'border-r sm:border-r-0'} sm:[&:nth-child(3n+1)]:border-r-0`}
              >
                <dt className="flex items-center gap-1.5 text-xs text-ink-muted">
                  <span className={`dot ${c.dot}`} aria-hidden="true" />
                  {c.label}
                </dt>
                <dd className="text-xl font-semibold tabular-nums text-ink mt-1">{c.value}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      {/* Violations */}
      <section aria-labelledby="violations-title" className="space-y-4 pt-2">
        <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
          <div>
            <h2 id="violations-title" className="text-lg font-semibold tracking-tight text-ink">
              Violations and remediation
            </h2>
            <p className="text-[13px] text-ink-muted mt-0.5">
              Showing {filteredViolations.length} of {violations.length} detected violations
            </p>
          </div>

          <div className="flex flex-col sm:flex-row gap-2.5">
            <div className="inline-flex rounded-md border border-line bg-paper p-0.5 overflow-x-auto" role="group" aria-label="Filter by severity">
              {filterOptions.map((opt) => {
                const active = severityFilter === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setSeverityFilter(opt.id)}
                    aria-pressed={active}
                    className={`h-8 px-2.5 rounded text-xs font-medium whitespace-nowrap transition-colors ${
                      active ? 'bg-forest text-white' : 'text-ink-soft hover:bg-sand'
                    }`}
                  >
                    {opt.label}
                    <span className={`ml-1.5 tabular-nums ${active ? 'text-white/75' : 'text-ink-faint'}`}>{opt.count}</span>
                  </button>
                );
              })}
            </div>
            <div className="relative sm:w-64">
              <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-ink-faint" aria-hidden="true" />
              <label htmlFor="violation-search" className="sr-only">Search violations</label>
              <input
                id="violation-search"
                type="text"
                placeholder="Search title or rule"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="input h-9 pl-9 text-[13px]"
              />
            </div>
          </div>
        </div>

        {filteredViolations.length > 0 ? (
          <ul className="space-y-4">
            {filteredViolations.map((v, idx) => {
              const rec = v.ai_recommendation;
              const isLoadingThis = loadingViolationId === v.id;
              const sev = getSeverity(v.severity);

              return (
                <li key={v.id || idx} className="card overflow-hidden">
                  <div className="flex">
                    <span className={`w-[3px] flex-shrink-0 ${sev.dot}`} aria-hidden="true" />
                    <div className="flex-1 min-w-0">
                      {/* Header */}
                      <div className="px-5 sm:px-6 pt-5 pb-4">
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div className="min-w-0 space-y-2">
                            <div className="flex flex-wrap items-center gap-2">
                              <SeverityBadge severity={v.severity} />
                              {v.wcag_criteria && (
                                <span className="badge badge-neutral">WCAG {v.wcag_criteria.replace(/^WCAG\s*/i, '')}</span>
                              )}
                              <code className="text-xs text-ink-muted">{v.rule_id}</code>
                            </div>
                            <h3 className="text-[15px] font-semibold text-ink leading-snug">{v.title}</h3>
                          </div>
                          {v.help_url && (
                            <a
                              href={v.help_url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 text-xs font-medium text-forest hover:underline underline-offset-2"
                            >
                              Rule documentation
                              <ExternalLink className="w-3 h-3" aria-hidden="true" />
                            </a>
                          )}
                        </div>
                        <p className="text-[13px] text-ink-soft leading-relaxed mt-2.5">{v.description}</p>
                      </div>

                      {/* Element + snippet */}
                      {(v.affected_element || v.html_snippet) && (
                        <div className="px-5 sm:px-6 pb-5 space-y-3">
                          {v.affected_element && (
                            <div>
                              <div className="text-xs font-medium text-ink-muted mb-1.5">Target selector</div>
                              <div className="rounded-md bg-canvas border border-line-soft px-3 py-2 font-mono text-xs text-ink break-all">
                                {v.affected_element}
                              </div>
                            </div>
                          )}
                          {v.html_snippet && (
                            <div>
                              <div className="text-xs font-medium text-ink-muted mb-1.5">Offending HTML</div>
                              <pre className="code-block">{v.html_snippet}</pre>
                            </div>
                          )}
                        </div>
                      )}

                      {/* Remediation */}
                      {rec ? (
                        <div className="border-t border-line-soft bg-canvas/50 px-5 sm:px-6 py-5">
                          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                            <h4 className="text-[13px] font-semibold text-ink">Suggested remediation</h4>
                            <span className={`badge ${rec.source === 'gemini_ai' ? 'bg-bronze-50 text-bronze-700 border-bronze-100' : 'badge-neutral'}`}>
                              {rec.source === 'gemini_ai' ? 'Generated by Gemini AI' : 'Curated WCAG 2.2 Fallback'}
                            </span>
                          </div>
                          {rec.note && rec.source !== 'gemini_ai' && (
                            <p className="text-xs text-ink-muted mb-3">
                              {rec.note}
                            </p>
                          )}

                          <div>
                            <RecSection label="Explanation">
                              <p className="text-[13px] text-ink-soft leading-relaxed">{rec.explanation}</p>
                            </RecSection>

                            {rec.user_impact && (
                              <RecSection label="Impact on users">
                                <p className="text-[13px] text-ink-soft leading-relaxed">{rec.user_impact}</p>
                              </RecSection>
                            )}

                            <RecSection label="Recommended fix">
                              <p className="text-[13px] text-ink leading-relaxed">{rec.suggested_solution}</p>
                            </RecSection>

                            {rec.corrected_code && (
                              <RecSection label="Corrected code">
                                <div className="relative">
                                  <button
                                    onClick={() => handleCopyCode(v.id, rec.corrected_code)}
                                    className="absolute top-2 right-2 inline-flex items-center gap-1 h-7 px-2 rounded text-2xs font-medium bg-white/10 text-[#E6E4DC] hover:bg-white/20 transition-colors"
                                  >
                                    {copiedId === v.id ? (
                                      <><Check className="w-3 h-3" /><span>Copied</span></>
                                    ) : (
                                      <><Copy className="w-3 h-3" /><span>Copy</span></>
                                    )}
                                  </button>
                                  <pre className="code-block pr-20">{rec.corrected_code}</pre>
                                </div>
                              </RecSection>
                            )}

                            {rec.verification_steps && (
                              <RecSection label="How to verify">
                                <p className="text-[13px] text-ink-soft leading-relaxed whitespace-pre-line">{rec.verification_steps}</p>
                              </RecSection>
                            )}
                          </div>
                        </div>
                      ) : (
                        <div className="border-t border-line-soft bg-canvas/50 px-5 sm:px-6 py-3.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                          <span className="text-[13px] text-ink-muted">Remediation guidance has not been generated for this violation yet.</span>
                          <button
                            onClick={() => handleGenerateSingleAi(v.id)}
                            disabled={isLoadingThis}
                            className="btn btn-sm btn-secondary self-start sm:self-auto"
                          >
                            {isLoadingThis ? (
                              <><Loader2 className="w-3.5 h-3.5 animate-spin" /><span>Generating…</span></>
                            ) : (
                              <span>Get AI recommendation</span>
                            )}
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        ) : (
          <div className="card px-6 py-12 text-center">
            {violations.length === 0 ? (
              <>
                <CheckCircle2 className="w-6 h-6 text-passed mx-auto" strokeWidth={1.75} aria-hidden="true" />
                <h3 className="text-[15px] font-semibold text-ink mt-3">No automated violations found</h3>
                <p className="text-[13px] text-ink-muted mt-1 max-w-sm mx-auto">
                  The scanned page conforms to all automated WCAG 2.2 Level A/AA rules evaluated.
                </p>
              </>
            ) : (
              <p className="text-[13px] text-ink-muted">No violations match the current filter or search.</p>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
