import React, { useMemo } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
  PieChart,
  Pie
} from 'recharts';
import { SEVERITY, SEVERITY_ORDER, PALETTE, CHART_TOOLTIP_STYLE } from '../utils/severity';

const CardHeader = ({ title, description, meta }) => (
  <div className="card-header">
    <div>
      <h2 className="section-title">{title}</h2>
      {description && <p className="section-desc">{description}</p>}
    </div>
    {meta && <span className="text-xs text-ink-muted whitespace-nowrap pt-0.5">{meta}</span>}
  </div>
);

const NoData = ({ message }) => (
  <div className="h-full min-h-[220px] flex flex-col items-center justify-center text-center px-6">
    <p className="text-[13px] font-medium text-ink-soft">No data yet</p>
    <p className="text-xs text-ink-muted mt-1 max-w-xs">{message}</p>
  </div>
);

export default function OverviewCharts({ scans = [] }) {
  const hasData = scans && scans.length > 0;

  // Aggregate severity data across real scans (consistent hex colors)
  const severityData = SEVERITY_ORDER.map((key) => ({
    key,
    name: SEVERITY[key].label,
    count: scans.reduce((acc, s) => acc + (s[`${key}_count`] || 0), 0),
    color: SEVERITY[key].hex,
  }));
  const totalIssues = severityData.reduce((a, d) => a + d.count, 0);

  // Score distribution for doughnut chart
  // Excellent (>=90, Forest #244C3A), Good (75-89, Sage #829681), Average (50-74, Gold #D5AD65), Low (<50, Red #B85C50)
  const doughnutData = useMemo(() => {
    const completed = scans.filter((s) => s.scan_status !== 'failed');
    const excellent = completed.filter((s) => s.accessibility_score >= 90).length;
    const good = completed.filter((s) => s.accessibility_score >= 75 && s.accessibility_score < 90).length;
    const average = completed.filter((s) => s.accessibility_score >= 50 && s.accessibility_score < 75).length;
    const low = completed.filter((s) => s.accessibility_score < 50).length;
    const total = completed.length;

    const slices = [
      { name: 'Excellent (90-100)', count: excellent, color: '#244C3A' },
      { name: 'Good (75-89)', count: good, color: '#829681' },
      { name: 'Average (50-74)', count: average, color: '#D5AD65' },
      { name: 'Low (<50)', count: low, color: '#B85C50' },
    ].filter(s => total === 0 ? true : s.count > 0);

    return { total, slices, raw: { excellent, good, average, low } };
  }, [scans]);

  const coverage = [
    {
      level: 'Level A',
      title: 'Essential accessibility',
      desc: 'Non-text content (alt attributes), keyboard navigation, form input labels and document language.',
    },
    {
      level: 'Level AA',
      title: 'Standard public compliance',
      desc: 'Colour contrast (4.5:1 minimum), text resizing, heading hierarchy and focus visibility.',
    },
    {
      level: 'WCAG 2.2',
      title: 'Latest additions',
      desc: 'Target size minimums, dragging alternatives and consistent help mechanisms.',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* A. Violation Severity Chart (Bar Chart) */}
        <section className="card lg:col-span-7 flex flex-col">
          <CardHeader
            title="Violation Severity Breakdown"
            description="Accumulated WCAG 2.2 violations categorized by impact"
            meta={hasData ? `${totalIssues.toLocaleString()} issues across ${scans.length} scans` : null}
          />
          <div className="card-body flex-1">
            {hasData ? (
              <div className="grid grid-cols-1 sm:grid-cols-[1fr_160px] gap-6 items-center">
                <ResponsiveContainer width="100%" height={230}>
                  <BarChart data={severityData} margin={{ top: 8, right: 4, left: -16, bottom: 0 }} barCategoryGap="30%">
                    <CartesianGrid stroke={PALETTE.lineSoft} vertical={false} />
                    <XAxis dataKey="name" tick={{ fontSize: 12, fill: PALETTE.muted }} axisLine={{ stroke: PALETTE.line }} tickLine={false} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: PALETTE.muted }} axisLine={false} tickLine={false} />
                    <Tooltip
                      cursor={{ fill: PALETTE.canvas }}
                      contentStyle={CHART_TOOLTIP_STYLE}
                      formatter={(v) => [v.toLocaleString(), 'Violations']}
                    />
                    <Bar dataKey="count" radius={[3, 3, 0, 0]} isAnimationActive={false} maxBarSize={48}>
                      {severityData.map((entry) => (
                        <Cell key={entry.key} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>

                <ul className="space-y-3 sm:border-l sm:border-line-soft sm:pl-5">
                  {severityData.map((d) => (
                    <li key={d.key} className="flex items-center justify-between text-[13px]">
                      <span className="flex items-center gap-2 text-ink-soft">
                        <span className="w-2.5 h-2.5 rounded-xs" style={{ backgroundColor: d.color }} aria-hidden="true" />
                        {d.name}
                      </span>
                      <span className="font-semibold tabular-nums text-ink">{d.count.toLocaleString()}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <NoData message="Severity data will dynamically populate here once websites have been evaluated." />
            )}
          </div>
        </section>

        {/* B. Accessibility Score Distribution (Doughnut Chart) */}
        <section className="card lg:col-span-5 flex flex-col">
          <CardHeader
            title="Accessibility Score Distribution"
            description="Audit volume grouped by compliance tier"
            meta={hasData ? `${doughnutData.total} audits` : null}
          />
          <div className="card-body flex-1 flex flex-col justify-center">
            {hasData && doughnutData.total > 0 ? (
              <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
                {/* Doughnut with total in center */}
                <div className="relative w-[180px] h-[180px] flex-shrink-0">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Tooltip
                        contentStyle={CHART_TOOLTIP_STYLE}
                        formatter={(value, name) => [`${value} audits`, name]}
                      />
                      <Pie
                        data={doughnutData.slices}
                        dataKey="count"
                        nameKey="name"
                        cx="50%"
                        cy="50%"
                        innerRadius={52}
                        outerRadius={78}
                        stroke={PALETTE.white}
                        strokeWidth={2}
                        isAnimationActive={false}
                      >
                        {doughnutData.slices.map((entry, index) => (
                          <Cell key={`slice-${index}`} fill={entry.color} />
                        ))}
                      </Pie>
                    </PieChart>
                  </ResponsiveContainer>
                  {/* Center Total Count Label */}
                  <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                    <span className="text-2xl font-bold tracking-tight text-ink tabular-nums">
                      {doughnutData.total}
                    </span>
                    <span className="text-2xs font-medium uppercase tracking-wider text-ink-muted">
                      Scans
                    </span>
                  </div>
                </div>

                {/* Clean Aligned Legend */}
                <ul className="space-y-2 text-xs w-full max-w-[200px]">
                  <li className="flex items-center justify-between text-ink-soft">
                    <span className="flex items-center gap-2">
                      <span className="w-2.5 h-2.5 rounded-full bg-[#244C3A]" />
                      <span>Excellent (≥90)</span>
                    </span>
                    <span className="font-semibold text-ink tabular-nums">{doughnutData.raw.excellent}</span>
                  </li>
                  <li className="flex items-center justify-between text-ink-soft">
                    <span className="flex items-center gap-2">
                      <span className="w-2.5 h-2.5 rounded-full bg-[#829681]" />
                      <span>Good (75–89)</span>
                    </span>
                    <span className="font-semibold text-ink tabular-nums">{doughnutData.raw.good}</span>
                  </li>
                  <li className="flex items-center justify-between text-ink-soft">
                    <span className="flex items-center gap-2">
                      <span className="w-2.5 h-2.5 rounded-full bg-[#D5AD65]" />
                      <span>Average (50–74)</span>
                    </span>
                    <span className="font-semibold text-ink tabular-nums">{doughnutData.raw.average}</span>
                  </li>
                  <li className="flex items-center justify-between text-ink-soft">
                    <span className="flex items-center gap-2">
                      <span className="w-2.5 h-2.5 rounded-full bg-[#B85C50]" />
                      <span>Low (&lt;50)</span>
                    </span>
                    <span className="font-semibold text-ink tabular-nums">{doughnutData.raw.low}</span>
                  </li>
                </ul>
              </div>
            ) : (
              <NoData message="Distribution metrics will appear after the first website evaluation is completed." />
            )}
          </div>
        </section>
      </div>

      {/* Compliance coverage */}
      <section className="card">
        <CardHeader
          title="Standard Compliance Benchmarks"
          description="Automated audit coverage under WCAG 2.2 guidelines"
          meta="Level A & AA Rules"
        />
        <div className="grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-line-soft">
          {coverage.map((c) => (
            <div key={c.level} className="px-5 sm:px-6 py-5">
              <div className="text-xs font-semibold text-forest mb-1">{c.level}</div>
              <div className="text-[13px] font-medium text-ink">{c.title}</div>
              <p className="text-xs text-ink-muted mt-1.5 leading-relaxed">{c.desc}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
