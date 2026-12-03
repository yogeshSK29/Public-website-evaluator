import React, { useState, useMemo } from 'react';
import { 
  History, 
  Search, 
  Filter, 
  ArrowUpDown, 
  FileDown, 
  Loader2, 
  Eye, 
  GitCompare, 
  X, 
  CheckCircle2, 
  AlertTriangle, 
  Trash2,
  TrendingUp,
  Plus
} from 'lucide-react';
import { 
  ResponsiveContainer, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip as RechartsTooltip,
  AreaChart,
  Area
} from 'recharts';
import EmptyState from '../components/EmptyState';
import PageHeader from '../components/PageHeader';
import { downloadPdfReport, deleteScan, clearAllHistory } from '../services/api';
import { 
  SEVERITY, 
  PALETTE, 
  CHART_TOOLTIP_STYLE, 
  getScoreBand, 
  formatScore, 
  formatDate 
} from '../utils/severity';

export default function HistoryPage({ 
  scans = [], 
  onNavigateToScan, 
  onViewScanDetails,
  onRefreshHistory
}) {
  const [searchTerm, setSearchTerm] = useState('');
  const [filterScore, setFilterScore] = useState('all');
  const [sortBy, setSortBy] = useState('date-desc');
  const [downloadingId, setDownloadingId] = useState(null);
  
  // Deletion modals state
  const [scanToDelete, setScanToDelete] = useState(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [clearConfirmOpen, setClearConfirmOpen] = useState(false);
  const [isClearing, setIsClearing] = useState(false);
  const [actionError, setActionError] = useState(null);

  // Compare Scans state
  const [compareModalOpen, setCompareModalOpen] = useState(false);
  const [scanAId, setScanAId] = useState('');
  const [scanBId, setScanBId] = useState('');

  // Filtering & Sorting
  const processedScans = useMemo(() => {
    let list = scans.filter((scan) => {
      const targetStr = `${scan.url} ${scan.domain || ''}`.toLowerCase();
      const matchesSearch = targetStr.includes(searchTerm.toLowerCase());
      if (!matchesSearch) return false;

      if (filterScore === 'good') return scan.accessibility_score >= 80;
      if (filterScore === 'moderate') return scan.accessibility_score >= 50 && scan.accessibility_score < 80;
      if (filterScore === 'poor') return scan.accessibility_score < 50;

      return true;
    });

    return list.sort((a, b) => {
      switch (sortBy) {
        case 'date-asc':
          return new Date(a.created_at) - new Date(b.created_at);
        case 'score-desc':
          return b.accessibility_score - a.accessibility_score;
        case 'score-asc':
          return a.accessibility_score - b.accessibility_score;
        case 'violations-desc':
          return b.total_violations - a.total_violations;
        case 'violations-asc':
          return a.total_violations - b.total_violations;
        case 'date-desc':
        default:
          return new Date(b.created_at) - new Date(a.created_at);
      }
    });
  }, [scans, searchTerm, filterScore, sortBy]);

  // Historical trend data for Analytics (ordered chronologically)
  const scoreTrendData = useMemo(() => {
    if (!scans || scans.length === 0) return [];
    return [...scans]
      .sort((a, b) => new Date(a.created_at) - new Date(b.created_at))
      .slice(-12)
      .map((s, idx) => ({
        index: idx + 1,
        label: s.domain || (s.url ? s.url.replace(/^https?:\/\//, '').split('/')[0] : `Scan #${s.id}`),
        score: s.accessibility_score,
        violations: s.total_violations,
        date: s.created_at ? new Date(s.created_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }) : '',
      }));
  }, [scans]);

  const handleDownload = async (e, scan) => {
    e.stopPropagation();
    setDownloadingId(scan.id);
    try {
      await downloadPdfReport(scan.id, scan.domain || 'report');
    } catch (err) {
      alert("Failed to download PDF report: " + (err.detail || err.message || "Unknown error"));
    } finally {
      setDownloadingId(null);
    }
  };

  const handleOpenCompare = () => {
    if (scans.length >= 2) {
      setScanAId(String(scans[0].id));
      setScanBId(String(scans[1].id));
      setCompareModalOpen(true);
    }
  };

  const scanA = scans.find(s => String(s.id) === scanAId);
  const scanB = scans.find(s => String(s.id) === scanBId);

  const handleConfirmDeleteScan = async () => {
    if (!scanToDelete?.id) return;
    setIsDeleting(true);
    setActionError(null);
    try {
      await deleteScan(scanToDelete.id);
      setScanToDelete(null);
      if (onRefreshHistory) {
        await onRefreshHistory();
      }
    } catch (err) {
      setActionError(err.detail || err.message || "Failed to delete scan record");
    } finally {
      setIsDeleting(false);
    }
  };

  const handleConfirmClearAll = async () => {
    setIsClearing(true);
    setActionError(null);
    try {
      await clearAllHistory();
      setClearConfirmOpen(false);
      if (onRefreshHistory) {
        await onRefreshHistory();
      }
    } catch (err) {
      setActionError(err.detail || err.message || "Failed to clear history");
    } finally {
      setIsClearing(false);
    }
  };

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Page Header */}
      <PageHeader
        eyebrow="Audit Archive"
        title="Evaluation scan history"
        description="Review historical accessibility audits, inspect side-by-side comparative changes, and export certified PDF documentation."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {scans.length >= 2 && (
              <button
                type="button"
                onClick={handleOpenCompare}
                className="btn btn-secondary"
              >
                <GitCompare className="w-4 h-4 text-forest" />
                <span>Compare scans</span>
              </button>
            )}

            {scans.length > 0 && (
              <button
                type="button"
                onClick={() => {
                  setActionError(null);
                  setClearConfirmOpen(true);
                }}
                className="btn btn-danger-outline"
                aria-label="Clear all archived evaluations"
              >
                <Trash2 className="w-4 h-4" />
                <span>Clear history</span>
              </button>
            )}

            <button
              onClick={onNavigateToScan}
              className="btn btn-primary"
            >
              <Plus className="w-4 h-4" />
              <span>New scan</span>
            </button>
          </div>
        }
      />

      {/* Historical Score Comparison Chart */}
      {scans.length > 1 && (
        <section className="card overflow-hidden">
          <div className="card-header items-center">
            <div>
              <h2 className="section-title flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-forest" />
                <span>Accessibility score trend across audited sites</span>
              </h2>
              <p className="section-desc">
                Historical score progression (WCAG 2.2 Level A/AA)
              </p>
            </div>
            <span className="badge badge-neutral">
              {scans.length} audits logged
            </span>
          </div>

          <div className="card-body">
            <div className="h-[200px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={scoreTrendData} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                  <defs>
                    <linearGradient id="scoreGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor={PALETTE.forest} stopOpacity={0.15}/>
                      <stop offset="95%" stopColor={PALETTE.forest} stopOpacity={0.0}/>
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke={PALETTE.lineSoft} vertical={false} />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: PALETTE.muted }} axisLine={{ stroke: PALETTE.line }} tickLine={false} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: PALETTE.muted }} axisLine={false} tickLine={false} />
                  <RechartsTooltip 
                    formatter={(val) => [`${val}/100`, 'Accessibility Score']}
                    labelFormatter={(lbl, payload) => payload?.[0]?.payload?.date ? `${lbl} (${payload[0].payload.date})` : lbl}
                    contentStyle={CHART_TOOLTIP_STYLE}
                  />
                  <Area type="monotone" dataKey="score" stroke={PALETTE.forest} strokeWidth={2} fillOpacity={1} fill="url(#scoreGrad)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        </section>
      )}

      {/* Search, Filter & Sort Controls */}
      {scans.length > 0 && (
        <div className="flex flex-col md:flex-row gap-3 items-center justify-between">
          <div className="relative w-full md:w-80">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-ink-faint" />
            <input
              type="text"
              placeholder="Search by URL or domain..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="input h-9 pl-9 text-[13px]"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2.5 w-full md:w-auto">
            {/* Filter by score */}
            <div className="flex items-center space-x-1.5">
              <Filter className="w-4 h-4 text-ink-faint" />
              <select
                value={filterScore}
                onChange={(e) => setFilterScore(e.target.value)}
                className="select"
              >
                <option value="all">All scores</option>
                <option value="good">Good (80-100)</option>
                <option value="moderate">Moderate (50-79)</option>
                <option value="poor">Needs attention (&lt;50)</option>
              </select>
            </div>

            {/* Sort Dropdown */}
            <div className="flex items-center space-x-1.5">
              <ArrowUpDown className="w-4 h-4 text-ink-faint" />
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                className="select"
              >
                <option value="date-desc">Newest scan first</option>
                <option value="date-asc">Oldest scan first</option>
                <option value="score-desc">Highest score</option>
                <option value="score-asc">Lowest score</option>
                <option value="violations-desc">Most violations</option>
                <option value="violations-asc">Fewest violations</option>
              </select>
            </div>
          </div>
        </div>
      )}

      {/* Main Scan History Table */}
      <section className="card overflow-hidden">
        {processedScans.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col" className="!pl-5 sm:!pl-6">Website / Domain</th>
                  <th scope="col">Score</th>
                  <th scope="col" className="text-right">Violations</th>
                  <th scope="col" className="text-right">Critical</th>
                  <th scope="col">Date</th>
                  <th scope="col" className="text-right !pr-5 sm:!pr-6"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {processedScans.map((scan) => {
                  const isDownloading = downloadingId === scan.id;
                  const band = getScoreBand(scan.accessibility_score);
                  const failed = scan.scan_status === 'failed';

                  return (
                    <tr 
                      key={scan.id} 
                      onClick={() => onViewScanDetails && onViewScanDetails(scan.id)}
                      className="hover:bg-canvas cursor-pointer group"
                    >
                      <td className="!pl-5 sm:!pl-6 max-w-sm">
                        <div className="font-medium text-ink truncate group-hover:text-forest transition-colors">
                          {scan.domain || scan.url}
                        </div>
                        <div className="text-xs text-ink-muted truncate">{scan.url}</div>
                      </td>
                      <td>
                        {failed ? (
                          <span className="inline-flex items-center gap-1.5 text-xs text-critical-text font-medium">
                            <span className="dot bg-critical" />Failed
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-2">
                            <span className={`font-semibold tabular-nums ${band.text}`}>{formatScore(scan.accessibility_score)}</span>
                            <span className="text-xs text-ink-muted">{band.label}</span>
                          </span>
                        )}
                      </td>
                      <td className="text-right tabular-nums text-ink-soft">
                        {scan.total_violations}
                      </td>
                      <td className={`text-right tabular-nums font-medium ${scan.critical_count > 0 ? 'text-critical-text' : 'text-ink-muted'}`}>
                        {scan.critical_count}
                      </td>
                      <td className="text-xs text-ink-muted whitespace-nowrap">
                        {formatDate(scan.created_at, true)}
                      </td>
                      <td className="text-right !pr-5 sm:!pr-6 whitespace-nowrap">
                        <div className="inline-flex items-center space-x-1" onClick={(e) => e.stopPropagation()}>
                          <button
                            type="button"
                            onClick={() => {
                              if (onViewScanDetails) onViewScanDetails(scan.id);
                            }}
                            className="btn btn-sm btn-ghost"
                            title="View audit details"
                          >
                            <Eye className="w-3.5 h-3.5 text-ink-muted" />
                            <span>Details</span>
                          </button>

                          <button
                            type="button"
                            onClick={(e) => handleDownload(e, scan)}
                            disabled={isDownloading || failed}
                            className="btn btn-sm btn-ghost"
                            title={failed ? 'PDF report unavailable for uncompleted scans' : 'Download PDF Audit Certificate'}
                          >
                            {isDownloading ? (
                              <Loader2 className="w-3.5 h-3.5 animate-spin" />
                            ) : (
                              <FileDown className="w-3.5 h-3.5 text-ink-muted" />
                            )}
                            <span>PDF</span>
                          </button>

                          <button
                            type="button"
                            onClick={() => {
                              setActionError(null);
                              setScanToDelete(scan);
                            }}
                            className="icon-btn w-8 h-8 text-ink-muted hover:text-critical-text hover:bg-critical-bg"
                            aria-label={`Delete audit record for ${scan.domain || scan.url}`}
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="py-12 px-6">
            <EmptyState
              title={searchTerm ? "No matching scans found" : "Evaluation history is empty"}
              description={
                searchTerm 
                  ? `No previous audits match "${searchTerm}". Try adjusting your keywords or clearing the filter.` 
                  : "No websites have been audited yet. Complete WCAG compliance logs and downloadable PDF reports will be preserved here."
              }
              actionLabel={searchTerm ? "Clear search" : "Audit a website"}
              onAction={searchTerm ? () => setSearchTerm('') : onNavigateToScan}
            />
          </div>
        )}
      </section>

      {/* Compare Two Scans Modal */}
      {compareModalOpen && (
        <div 
          role="dialog"
          aria-modal="true"
          aria-labelledby="compare-modal-title"
          className="overlay"
          onKeyDown={(e) => {
            if (e.key === 'Escape') setCompareModalOpen(false);
          }}
        >
          <div className="dialog max-w-2xl text-left">
            <div className="card-header items-center">
              <div>
                <h3 id="compare-modal-title" className="section-title flex items-center gap-2">
                  <GitCompare className="w-4 h-4 text-forest" aria-hidden="true" />
                  Comparative accessibility evaluation
                </h3>
                <p className="section-desc">
                  Side-by-side comparison of WCAG compliance metrics between two audits
                </p>
              </div>
              <button 
                onClick={() => setCompareModalOpen(false)}
                className="icon-btn"
                aria-label="Close modal"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="card-body space-y-6">
              {/* Selectors */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-ink">Baseline audit (A):</label>
                  <select
                    value={scanAId}
                    onChange={(e) => setScanAId(e.target.value)}
                    className="select w-full"
                  >
                    {scans.map(s => (
                      <option key={s.id} value={s.id}>
                        #{s.id} - {s.domain || s.url} ({formatScore(s.accessibility_score)}/100)
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-ink">Comparison audit (B):</label>
                  <select
                    value={scanBId}
                    onChange={(e) => setScanBId(e.target.value)}
                    className="select w-full"
                  >
                    {scans.map(s => (
                      <option key={s.id} value={s.id}>
                        #{s.id} - {s.domain || s.url} ({formatScore(s.accessibility_score)}/100)
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {/* Comparison Cards */}
              {scanA && scanB && (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 gap-4">
                    {/* Scan A */}
                    <div className="p-4 rounded-md border border-line bg-canvas space-y-2">
                      <span className="eyebrow block">Audit A</span>
                      <h4 className="text-[13px] font-semibold text-ink truncate">{scanA.domain || scanA.url}</h4>
                      <div className="flex items-baseline gap-1">
                        <span className="text-2xl font-semibold tabular-nums text-ink">{formatScore(scanA.accessibility_score)}</span>
                        <span className="text-xs text-ink-muted">/100</span>
                      </div>
                      <div className="text-xs text-ink-soft space-y-1 pt-1 border-t border-line-soft">
                        <div className="flex justify-between"><span>Violations:</span> <b className="text-ink">{scanA.total_violations}</b></div>
                        <div className="flex justify-between"><span>Critical:</span> <b className="text-critical-text">{scanA.critical_count}</b></div>
                        <div className="flex justify-between"><span>Passed:</span> <b className="text-passed-text">{scanA.passed_count}</b></div>
                      </div>
                    </div>

                    {/* Scan B */}
                    <div className="p-4 rounded-md border border-line bg-canvas space-y-2">
                      <span className="eyebrow block">Audit B</span>
                      <h4 className="text-[13px] font-semibold text-ink truncate">{scanB.domain || scanB.url}</h4>
                      <div className="flex items-baseline gap-1">
                        <span className="text-2xl font-semibold tabular-nums text-ink">{formatScore(scanB.accessibility_score)}</span>
                        <span className="text-xs text-ink-muted">/100</span>
                      </div>
                      <div className="text-xs text-ink-soft space-y-1 pt-1 border-t border-line-soft">
                        <div className="flex justify-between"><span>Violations:</span> <b className="text-ink">{scanB.total_violations}</b></div>
                        <div className="flex justify-between"><span>Critical:</span> <b className="text-critical-text">{scanB.critical_count}</b></div>
                        <div className="flex justify-between"><span>Passed:</span> <b className="text-passed-text">{scanB.passed_count}</b></div>
                      </div>
                    </div>
                  </div>

                  {/* Delta Banner */}
                  {(() => {
                    const scoreDelta = (scanB.accessibility_score - scanA.accessibility_score).toFixed(1);
                    const violationDelta = scanB.total_violations - scanA.total_violations;
                    const isImproved = parseFloat(scoreDelta) >= 0;

                    return (
                      <div className={`p-4 rounded-md border text-xs sm:text-[13px] flex items-center justify-between ${
                        isImproved ? 'bg-passed-bg border-passed-line text-passed-text' : 'bg-critical-bg border-critical-line text-critical-text'
                      }`}>
                        <div>
                          <span className="font-semibold">Score difference (B vs A):</span> {isImproved ? `+${scoreDelta}` : scoreDelta} points
                          <span className="block text-xs opacity-90 mt-0.5">
                            {isImproved ? 'Higher accessibility rating in Audit B' : 'Lower accessibility rating in Audit B'}
                          </span>
                        </div>
                        <div className="text-right">
                          <span className="font-semibold">Violations delta:</span> {violationDelta >= 0 ? `+${violationDelta}` : violationDelta}
                        </div>
                      </div>
                    );
                  })()}
                </div>
              )}

              <div className="flex justify-end pt-2 border-t border-line-soft">
                <button
                  onClick={() => setCompareModalOpen(false)}
                  className="btn btn-secondary"
                >
                  Close comparison
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Action Error Notification */}
      {actionError && (
        <div 
          role="alert"
          className="fixed bottom-6 right-6 z-50 alert alert-error max-w-md shadow-overlay animate-riseIn"
        >
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          <span className="text-xs">{actionError}</span>
          <button 
            type="button" 
            onClick={() => setActionError(null)}
            className="icon-btn w-6 h-6 -mr-1"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Individual Scan Deletion Confirmation Modal */}
      {scanToDelete && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-scan-title"
          className="overlay"
          onKeyDown={(e) => {
            if (e.key === 'Escape') setScanToDelete(null);
          }}
        >
          <div className="dialog max-w-md p-6 space-y-4 text-left">
            <div className="w-10 h-10 rounded-md bg-critical-bg border border-critical-line text-critical-text flex items-center justify-center">
              <Trash2 className="w-5 h-5" aria-hidden="true" />
            </div>

            <div>
              <h3 id="delete-scan-title" className="text-base font-semibold text-ink">
                Delete audit record?
              </h3>
              <p className="text-xs text-ink-soft mt-1.5 leading-relaxed">
                Are you sure you want to delete the accessibility audit for{' '}
                <strong className="text-ink font-mono font-medium">{scanToDelete.url || scanToDelete.domain}</strong>?
                Associated violation findings and AI remediation advice will be permanently removed.
              </p>
            </div>

            <div className="flex items-center justify-end space-x-2 pt-2 border-t border-line-soft">
              <button
                type="button"
                onClick={() => setScanToDelete(null)}
                disabled={isDeleting}
                className="btn btn-secondary"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmDeleteScan}
                disabled={isDeleting}
                className="btn btn-danger"
              >
                {isDeleting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                <span>{isDeleting ? 'Deleting...' : 'Delete scan'}</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Clear All History Confirmation Modal */}
      {clearConfirmOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="clear-history-title"
          className="overlay"
          onKeyDown={(e) => {
            if (e.key === 'Escape') setClearConfirmOpen(false);
          }}
        >
          <div className="dialog max-w-md p-6 space-y-4 text-left">
            <div className="w-10 h-10 rounded-md bg-critical-bg border border-critical-line text-critical-text flex items-center justify-center">
              <AlertTriangle className="w-5 h-5" aria-hidden="true" />
            </div>

            <div>
              <h3 id="clear-history-title" className="text-base font-semibold text-ink">
                Clear entire scan history?
              </h3>
              <p className="text-xs text-ink-soft mt-1.5 leading-relaxed">
                This will permanently delete all <strong className="text-ink font-semibold">{scans.length}</strong> archived audit records, violation breakdowns, and AI recommendations.
              </p>
              <p className="text-xs text-critical-text font-medium mt-2">
                This action is irreversible. All historical trends and comparisons will be reset.
              </p>
            </div>

            <div className="flex items-center justify-end space-x-2 pt-2 border-t border-line-soft">
              <button
                type="button"
                onClick={() => setClearConfirmOpen(false)}
                disabled={isClearing}
                className="btn btn-secondary"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmClearAll}
                disabled={isClearing}
                className="btn btn-danger"
              >
                {isClearing && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                <span>{isClearing ? 'Clearing...' : 'Yes, clear all history'}</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
