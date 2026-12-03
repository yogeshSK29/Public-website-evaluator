import React from 'react';

/**
 * Consistent page heading block used at the top of every view.
 */
export default function PageHeader({ eyebrow, title, description, actions, children }) {
  return (
    <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between pb-6 border-b border-line">
      <div className="min-w-0">
        {eyebrow && <div className="eyebrow mb-2">{eyebrow}</div>}
        <h1 className="page-title">{title}</h1>
        {description && (
          <p className="text-sm text-ink-muted mt-1.5 max-w-2xl leading-relaxed">{description}</p>
        )}
        {children}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2 flex-shrink-0">{actions}</div>}
    </div>
  );
}
