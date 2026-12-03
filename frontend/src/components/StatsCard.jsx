import React from 'react';

/**
 * Minimal metric card.
 * tone: 'default' | 'critical' | 'good' | 'warning' – colours the value only.
 */
export default function StatsCard({
  title,
  value,
  unit,
  subtitle,
  icon: Icon,
  tone = 'default',
  badge = null,
}) {
  const toneClass = {
    default: 'text-ink',
    critical: 'text-critical-text',
    good: 'text-passed-text',
    warning: 'text-serious-text',
  }[tone] || 'text-ink';

  return (
    <div className="card p-5 flex flex-col justify-between min-h-[128px]">
      <div className="flex items-start justify-between gap-3">
        <span className="text-[13px] font-medium text-ink-muted">{title}</span>
        {Icon && <Icon className="w-4 h-4 text-ink-faint flex-shrink-0" strokeWidth={1.75} aria-hidden="true" />}
      </div>

      <div className="mt-4">
        <div className="flex items-baseline gap-1.5">
          <span className={`text-[28px] leading-none font-semibold tracking-tight tabular-nums ${toneClass}`}>
            {value}
          </span>
          {unit && <span className="text-sm text-ink-faint font-medium">{unit}</span>}
          {badge && <span className="ml-auto badge badge-neutral">{badge}</span>}
        </div>
        {subtitle && <p className="text-xs text-ink-muted mt-2 truncate">{subtitle}</p>}
      </div>
    </div>
  );
}
