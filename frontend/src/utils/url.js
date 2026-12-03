/**
 * Utility functions for URL normalization and domain parsing.
 * Used for accurate unique website metrics and deduplication.
 */

export function normalizeUrl(url) {
  if (!url || typeof url !== 'string') return '';
  try {
    const trimmed = url.trim();
    const parsed = new URL(trimmed.startsWith('http') ? trimmed : `https://${trimmed}`);
    const scheme = parsed.protocol.toLowerCase();
    let host = parsed.host.toLowerCase();
    
    // Remove standard ports
    if ((scheme === 'http:' && parsed.port === '80') || (scheme === 'https:' && parsed.port === '443')) {
      host = parsed.hostname.toLowerCase();
    }

    let pathname = parsed.pathname;
    if (pathname === '/') {
      pathname = '';
    } else if (pathname.endsWith('/') && pathname.length > 1) {
      pathname = pathname.slice(0, -1);
    }

    // Sort query parameters to treat ?a=1&b=2 identically to ?b=2&a=1
    const searchParams = new URLSearchParams(parsed.search);
    searchParams.sort();
    const query = searchParams.toString();
    const search = query ? `?${query}` : '';

    return `${scheme}//${host}${pathname}${search}`;
  } catch {
    return url.trim().toLowerCase().replace(/\/+$/, '');
  }
}

export function extractDomain(url) {
  if (!url) return 'Portal';
  try {
    const parsed = new URL(url.startsWith('http') ? url : `https://${url}`);
    return parsed.hostname;
  } catch {
    return url.replace(/^https?:\/\//, '').split('/')[0];
  }
}
