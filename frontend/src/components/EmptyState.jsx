import React from 'react';
import { Plus } from 'lucide-react';

export default function EmptyState({
  title = "No scans yet",
  description = "No accessibility audits have been performed yet. Enter a public website URL to run your first automated WCAG 2.2 audit.",
  actionLabel = "Run first audit",
  onAction,
  icon: Icon,
  bordered = false,
}) {
  return (
    <div className={`text-center py-12 px-6 ${bordered ? 'card' : ''}`}>
      {Icon && (
        <div className="w-10 h-10 rounded-md border border-line bg-canvas text-ink-muted mx-auto flex items-center justify-center mb-4">
          <Icon className="w-5 h-5" strokeWidth={1.75} aria-hidden="true" />
        </div>
      )}
      <h3 className="text-[15px] font-semibold text-ink tracking-tight">{title}</h3>
      <p className="text-[13px] text-ink-muted mt-1.5 leading-relaxed max-w-md mx-auto">{description}</p>
      {onAction && actionLabel && (
        <button type="button" onClick={onAction} className="btn btn-primary mt-5">
          <Plus className="w-4 h-4" aria-hidden="true" />
          <span>{actionLabel}</span>
        </button>
      )}
    </div>
  );
}
