import React from 'react';
import {
  LayoutGrid,
  ScanSearch,
  History,
  BookOpen,
  ShieldCheck,
  X
} from 'lucide-react';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutGrid },
  { id: 'scanner', label: 'New Scan', icon: ScanSearch },
  { id: 'history', label: 'Scan History', icon: History },
  { id: 'about', label: 'About', icon: BookOpen },
];

const ENGINE_ITEMS = [
  ['Standard', 'WCAG 2.2 A / AA'],
  ['Rules engine', 'axe-core'],
  ['Browser', 'Playwright Chromium'],
  ['Remediation', 'Google Gemini'],
];

export default function Sidebar({ currentTab, setCurrentTab, mobileOpen, setMobileOpen, health }) {
  const isHealthy = health?.status === 'healthy';
  const activeTab = currentTab === 'results' ? null : currentTab;

  const handleNavClick = (id) => {
    setCurrentTab(id);
    if (mobileOpen) setMobileOpen(false);
  };

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-ink/50 backdrop-blur-xs z-40 lg:hidden animate-fadeIn"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        aria-label="Main Navigation"
        className={`fixed top-0 bottom-0 left-0 z-50 w-60 bg-forest-800 text-[#F7F6F2] border-r border-forest-700 flex flex-col transition-transform duration-200 ease-out lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Brand Header - Restored Original ShieldCheck Icon */}
        <div className="h-16 flex items-center justify-between px-5 border-b border-forest-700/80">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-8 h-8 rounded-md bg-forest border border-sage/35 flex items-center justify-center flex-shrink-0">
              <ShieldCheck className="w-[18px] h-[18px] text-[#F7F6F2]" strokeWidth={1.85} aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <span className="text-[15px] font-semibold tracking-tight text-[#F7F6F2] block leading-tight">
                AccessPulse
              </span>
              <span className="text-[10px] text-sage-100/75 font-medium tracking-wider uppercase block leading-tight mt-0.5">
                WCAG 2.2 Evaluator
              </span>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation sidebar"
            className="lg:hidden p-1.5 rounded-md text-[#EEEDE7]/70 hover:text-white hover:bg-forest-700 transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Navigation Items */}
        <nav className="flex-1 px-3 py-5 overflow-y-auto">
          <div className="px-2.5 mb-2 text-2xs font-semibold uppercase tracking-[0.08em] text-[#EEEDE7]/50">Workspace</div>
          <ul className="space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <li key={item.id}>
                  <button
                    onClick={() => handleNavClick(item.id)}
                    aria-current={isActive ? 'page' : undefined}
                    className={`relative w-full flex items-center gap-3 h-9 px-3 rounded-md text-[13px] transition-colors ${
                      isActive
                        ? 'bg-forest text-white font-semibold shadow-xs ring-1 ring-sage/30'
                        : 'text-[#EEEDE7]/80 font-medium hover:bg-forest-700 hover:text-white'
                    }`}
                  >
                    {isActive && (
                      <span className="absolute left-0 top-2 bottom-2 w-[3px] rounded-r bg-sage" aria-hidden="true" />
                    )}
                    <Icon
                      className={`w-4 h-4 ${isActive ? 'text-sage-100' : 'text-[#EEEDE7]/60'}`}
                      strokeWidth={1.75}
                      aria-hidden="true"
                    />
                    <span>{item.label}</span>
                  </button>
                </li>
              );
            })}
          </ul>

          <div className="px-2.5 mt-8 mb-2 text-2xs font-semibold uppercase tracking-[0.08em] text-[#EEEDE7]/50">Engine</div>
          <dl className="px-2.5 space-y-2 text-xs">
            {ENGINE_ITEMS.map(([k, v]) => (
              <div key={k} className="flex items-baseline justify-between gap-2">
                <dt className="text-[#EEEDE7]/60">{k}</dt>
                <dd className="text-[#EEEDE7] font-medium text-right">{v}</dd>
              </div>
            ))}
          </dl>
        </nav>

        {/* System Health Status Footer */}
        <div className="px-5 py-4 border-t border-forest-700/80 bg-forest-900/40">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#EEEDE7]/70">API service</span>
            <span className={`inline-flex items-center gap-1.5 text-xs font-semibold ${isHealthy ? 'text-emerald-300' : 'text-amber-300'}`}>
              <span className={`w-1.5 h-1.5 rounded-full ${isHealthy ? 'bg-emerald-400' : 'bg-amber-400'}`} />
              {isHealthy ? 'Connected' : 'Standby'}
            </span>
          </div>
          <p className="text-2xs text-[#EEEDE7]/50 mt-1 truncate">
            SQLite {health?.database_connected ? 'active' : 'offline'} · v{health?.version || '1.0.0'}
          </p>
        </div>
      </aside>
    </>
  );
}
