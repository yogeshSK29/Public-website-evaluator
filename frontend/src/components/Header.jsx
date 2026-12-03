import React from 'react';
import { Menu, ExternalLink, Plus, RotateCw, ShieldCheck } from 'lucide-react';
import { API_DOCS_URL } from '../services/api';

const TAB_LABELS = {
  dashboard: 'Dashboard',
  scanner: 'New Scan',
  history: 'Scan History',
  about: 'About',
  results: 'Audit Report',
};

export default function Header({
  currentTab,
  setCurrentTab,
  setMobileOpen,
  health,
  refreshHealth,
  loadingHealth
}) {
  const isHealthy = health?.status === 'healthy';

  return (
    <header className="sticky top-0 z-30 h-14 bg-canvas/95 border-b border-line px-4 sm:px-6 lg:px-10 flex items-center justify-between">
      {/* Left: mobile toggle + breadcrumb */}
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          aria-label="Open mobile navigation"
          className="lg:hidden icon-btn -ml-1.5"
        >
          <Menu className="w-5 h-5" />
        </button>

        <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-[13px] min-w-0">
          <span className="inline-flex items-center gap-1.5 text-ink-muted lg:hidden">
            <ShieldCheck className="w-4 h-4 text-forest flex-shrink-0" strokeWidth={1.85} aria-hidden="true" />
            <span className="font-semibold text-ink">AccessPulse</span>
          </span>
          <span className="hidden lg:inline text-ink-muted">AccessPulse</span>
          <span className="text-ink-faint" aria-hidden="true">/</span>
          <span className="font-medium text-ink truncate" aria-current="page">
            {TAB_LABELS[currentTab] || 'Dashboard'}
          </span>
        </nav>
      </div>

      {/* Right: status + actions */}
      <div className="flex items-center gap-1.5 sm:gap-2">
        <button
          onClick={refreshHealth}
          disabled={loadingHealth}
          title="Re-check backend API health"
          className="btn btn-sm btn-ghost"
        >
          {loadingHealth ? (
            <RotateCw className="w-3.5 h-3.5 animate-spin text-ink-muted" aria-hidden="true" />
          ) : (
            <span className={`dot ${isHealthy ? 'bg-passed' : 'bg-serious'}`} aria-hidden="true" />
          )}
          <span className="hidden md:inline text-ink-muted">API</span>
          <span className={isHealthy ? 'text-passed-text' : 'text-serious-text'}>
            {loadingHealth ? 'Checking' : isHealthy ? 'Online' : 'Degraded'}
          </span>
        </button>

        <a
          href={API_DOCS_URL}
          target="_blank"
          rel="noreferrer"
          className="hidden sm:inline-flex btn btn-sm btn-ghost"
          title="Open FastAPI interactive documentation"
        >
          <span>API Docs</span>
          <ExternalLink className="w-3 h-3 text-ink-faint" aria-hidden="true" />
        </a>

        {currentTab !== 'scanner' && (
          <button
            onClick={() => setCurrentTab('scanner')}
            className="hidden sm:inline-flex btn btn-sm btn-primary ml-1"
          >
            <Plus className="w-3.5 h-3.5" aria-hidden="true" />
            <span>New Scan</span>
          </button>
        )}
      </div>
    </header>
  );
}
