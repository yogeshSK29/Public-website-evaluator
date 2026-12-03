import React, { useMemo } from 'react';
import {
  Globe2,
  Gauge,
  AlertTriangle,
  OctagonAlert,
  Layers,
  Plus,
  ArrowRight,
  FileSearch
} from 'lucide-react';
import StatsCard from '../components/StatsCard';
import UrlScannerInput from '../components/UrlScannerInput';
import OverviewCharts from '../components/OverviewCharts';
import EmptyState from '../components/EmptyState';
import PageHeader from '../components/PageHeader';
import { normalizeUrl } from '../utils/url';
import { getScoreBand, formatScore, formatDate } from '../utils/severity';

export default function DashboardPage({ 
  scans = [], 
  onNavigateToScan, 
  onStartScan, 
  onViewScanDetails,
  isScanning 
}) {
  const totalScans = scans.length;
  
  // Calculate distinct unique websites scanned using robust URL normalization
  const uniqueWebsites = useMemo(() => {
    const uniqueSet = new Set();
    scans.forEach((s) => {
      const rawUrl = s.url || (s.website && s.website.url);
      if (rawUrl) {
        uniqueSet.add(normalizeUrl(rawUrl));
      }
    });
    return uniqueSet.size;
  }, [scans]);

  const avgScore = totalScans > 0 
    ? Math.round(scans.reduce((acc, s) => acc + (s.accessibility_score || 0), 0) / totalScans) 
    : 0;
  const totalViolations = scans.reduce((acc, s) => acc + (s.total_violations || 0), 0);
  const criticalViolations = scans.reduce((acc, s) => acc + (s.critical_count || 0), 0);
  const avgBand = getScoreBand(avgScore);

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Required Heading & Supporting Description */}
      <PageHeader
        eyebrow="Analytics Platform"
        title="Accessibility Overview"
        description="Monitor website accessibility performance, identify WCAG issues and track improvements across evaluated websites."
        actions={
          <button onClick={onNavigateToScan} className="btn btn-primary">
            <Plus className="w-4 h-4" aria-hidden="true" />
            <span>New Scan</span>
          </button>
        }
      />

      {/* Required Statistics Cards */}
      <section aria-label="Key statistics" className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <StatsCard
          title="Total Scans"
          value={totalScans}
          subtitle={totalScans > 0 ? "Total audits performed" : "No evaluations recorded"}
          icon={Layers}
        />
        <StatsCard
          title="Unique Websites"
          value={uniqueWebsites}
          subtitle={uniqueWebsites > 0 ? "Distinct public portals" : "No sites evaluated yet"}
          icon={Globe2}
        />
        <StatsCard
          title="Average Accessibility Score"
          value={totalScans > 0 ? avgScore : "—"}
          unit={totalScans > 0 ? "/ 100" : null}
          subtitle={totalScans > 0 ? `Compliance tier: ${avgBand.label}` : "Awaiting first scan"}
          icon={Gauge}
          tone={totalScans > 0 ? (avgScore >= 80 ? 'good' : avgScore >= 50 ? 'warning' : 'critical') : 'default'}
        />
        <StatsCard
          title="Total Violations"
          value={totalViolations.toLocaleString()}
          subtitle={totalScans > 0 ? "WCAG criteria issues logged" : "No issues logged"}
          icon={AlertTriangle}
        />
        <StatsCard
          title="Critical Violations"
          value={criticalViolations.toLocaleString()}
          subtitle={criticalViolations > 0 ? "Severe accessibility barriers" : "Zero critical issues"}
          icon={OctagonAlert}
          tone={criticalViolations > 0 ? 'critical' : 'default'}
        />
      </section>

      {/* Website scanning section with specified copy: Evaluate Public Website */}
      <UrlScannerInput
        onScan={onStartScan}
        isScanning={isScanning}
        title="Evaluate Public Website"
        description="Enter the public URL of any government portal, educational platform, hospital website, or public service to run an automated audit."
      />

      {/* Charts: Violation Severity Bar Chart + Score Distribution Doughnut */}
      <OverviewCharts scans={scans} />

      {/* Recent scans table */}
      <section className="card overflow-hidden">
        <div className="card-header items-center">
          <div>
            <h2 className="section-title">Recently Evaluated Websites</h2>
            <p className="section-desc">Audited public websites with compliance ratings and violation counts</p>
          </div>
        </div>

        {scans.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col" className="!pl-5 sm:!pl-6">Website URL</th>
                  <th scope="col">Score</th>
                  <th scope="col" className="text-right">Violations</th>
                  <th scope="col" className="text-right">Critical</th>
                  <th scope="col">Date</th>
                  <th scope="col" className="text-right !pr-5 sm:!pr-6"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {scans.slice(0, 5).map((scan) => {
                  const band = getScoreBand(scan.accessibility_score);
                  const failed = scan.scan_status === 'failed';
                  return (
                    <tr 
                      key={scan.id} 
                      onClick={() => onViewScanDetails && onViewScanDetails(scan.id)}
                      className="hover:bg-canvas cursor-pointer group"
                    >
                      <td className="!pl-5 sm:!pl-6 max-w-xs">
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
                      <td className="text-right tabular-nums text-ink-soft">{scan.total_violations}</td>
                      <td className={`text-right tabular-nums font-medium ${scan.critical_count > 0 ? 'text-critical-text' : 'text-ink-muted'}`}>
                        {scan.critical_count}
                      </td>
                      <td className="text-ink-muted whitespace-nowrap">{formatDate(scan.created_at)}</td>
                      <td className="text-right !pr-5 sm:!pr-6">
                        <button 
                          onClick={(e) => {
                            e.stopPropagation();
                            if (onViewScanDetails) onViewScanDetails(scan.id);
                          }}
                          className="inline-flex items-center gap-1 text-xs font-semibold text-forest hover:text-forest-700"
                        >
                          View Report
                          <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState 
            icon={FileSearch}
            title="No Recent Scans Available"
            description="The evaluation database currently has no website scan records. Submit a public URL above to launch an automated audit."
            actionLabel="Start Evaluation"
            onAction={onNavigateToScan}
          />
        )}
      </section>
    </div>
  );
}
