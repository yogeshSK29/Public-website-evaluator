// Shared design system tokens & severity helpers
// Exactly reflecting:
// Primary accent: Deep Forest Green (#244C3A)
// Secondary accent: Muted Sage (#829681)
// Supporting green: Soft Green (#527A60)
// Main background: Warm Ivory (#F7F6F2)
// Secondary background: Soft Neutral (#EEEDE7)
// Primary text: Charcoal (#252923)
// Secondary text: Muted Grey (#777B73)
// Borders: Warm Grey (#DEDCD3)
// Highlight accent: Champagne Bronze (#B49A6C)

export const PALETTE = {
  forest: '#244C3A',
  sage: '#829681',
  softGreen: '#527A60',
  canvas: '#F7F6F2',
  sand: '#EEEDE7',
  ink: '#252923',
  muted: '#777B73',
  line: '#DEDCD3',
  lineSoft: '#E9E7E0',
  bronze: '#B49A6C',
  white: '#FFFFFF',
};

// Specified Severity mapping:
// Critical: Muted Red #B85C50
// Serious: Muted Amber #C58B3C
// Moderate: Soft Gold #D5AD65
// Minor: Neutral Grey #92978D
export const SEVERITY = {
  critical: {
    label: 'Critical',
    hex: '#B85C50',
    dot: 'bg-critical',
    text: 'text-critical-text',
    badge: 'bg-critical-bg text-critical-text border-critical-line',
  },
  serious: {
    label: 'Serious',
    hex: '#C58B3C',
    dot: 'bg-serious',
    text: 'text-serious-text',
    badge: 'bg-serious-bg text-serious-text border-serious-line',
  },
  moderate: {
    label: 'Moderate',
    hex: '#D5AD65',
    dot: 'bg-moderate',
    text: 'text-moderate-text',
    badge: 'bg-moderate-bg text-moderate-text border-moderate-line',
  },
  minor: {
    label: 'Minor',
    hex: '#92978D',
    dot: 'bg-minor',
    text: 'text-minor-text',
    badge: 'bg-minor-bg text-minor-text border-minor-line',
  },
  passed: {
    label: 'Passed',
    hex: '#527A60',
    dot: 'bg-passed',
    text: 'text-passed-text',
    badge: 'bg-passed-bg text-passed-text border-passed-line',
  },
};

export const SEVERITY_ORDER = ['critical', 'serious', 'moderate', 'minor'];

export const getSeverity = (severity) =>
  SEVERITY[severity?.toLowerCase()] || SEVERITY.minor;

// Specified Doughnut Chart & Score tiers mapping:
// Excellent scores (>= 90): Forest Green #244C3A
// Good scores (75-89): Muted Sage #829681
// Average scores (50-74): Muted Gold #D5AD65
// Low scores (< 50): Muted Red #B85C50
export const getScoreBand = (score) => {
  const s = Number(score) || 0;
  if (s >= 90) {
    return { key: 'excellent', label: 'Excellent', text: 'text-forest', bar: 'bg-forest', hex: '#244C3A', badge: 'bg-forest-50 text-forest border-forest-200' };
  }
  if (s >= 75) {
    return { key: 'good', label: 'Good', text: 'text-sage-600', bar: 'bg-sage', hex: '#829681', badge: 'bg-[#F0F4F0] text-sage-600 border-sage/40' };
  }
  if (s >= 50) {
    return { key: 'average', label: 'Average', text: 'text-moderate-text', bar: 'bg-moderate', hex: '#D5AD65', badge: SEVERITY.moderate.badge };
  }
  return { key: 'low', label: 'Low', text: 'text-critical-text', bar: 'bg-critical', hex: '#B85C50', badge: SEVERITY.critical.badge };
};

export const formatScore = (score) => {
  const n = Number(score);
  if (!Number.isFinite(n)) return '—';
  return Number.isInteger(n) ? String(n) : n.toFixed(1);
};

export const formatDate = (value, withTime = false) => {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    ...(withTime ? { hour: '2-digit', minute: '2-digit' } : {}),
  });
};

export const formatTime = (value) => {
  if (!value) return '';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '';
  return d.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' });
};

export const CHART_TOOLTIP_STYLE = {
  backgroundColor: '#FFFFFF',
  border: '1px solid #DEDCD3',
  borderRadius: '6px',
  fontSize: '12px',
  color: '#252923',
  boxShadow: '0 4px 12px -4px rgba(37, 41, 35, 0.12)',
  padding: '8px 10px',
};
