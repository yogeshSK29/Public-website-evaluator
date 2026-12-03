import React, { useState } from 'react';
import { 
  Globe, 
  Search, 
  AlertCircle, 
  CheckCircle2, 
  X
} from 'lucide-react';

export default function UrlScannerInput({ onScan, isScanning = false }) {
  const [url, setUrl] = useState('');
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Example public portal test presets
  const sampleUrls = [
    { label: 'W3C WAI', url: 'https://www.w3.org/WAI/' },
    { label: 'Wikipedia', url: 'https://www.wikipedia.org' },
    { label: 'Digital.gov', url: 'https://digital.gov' },
  ];

  const validateUrl = (rawUrl) => {
    const trimmed = rawUrl.trim();
    if (!trimmed) {
      return { valid: false, message: 'Please enter a website URL to evaluate.' };
    }

    let parsed;
    try {
      parsed = new URL(trimmed);
    } catch (e) {
      if (!trimmed.startsWith('http://') && !trimmed.startsWith('https://')) {
        return { 
          valid: false, 
          message: 'Please include the protocol prefix, e.g. https://' + trimmed 
        };
      }
      return { valid: false, message: 'Invalid URL format. Please provide a valid web address.' };
    }

    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
      return { 
        valid: false, 
        message: 'Only public HTTP and HTTPS websites can be evaluated.' 
      };
    }

    const host = parsed.hostname.toLowerCase();

    // Check for loopback, localhost, and internal ranges
    if (
      host === 'localhost' || 
      host === '127.0.0.1' || 
      host === '::1' || 
      host === '0.0.0.0' || 
      host.endsWith('.local') ||
      host.endsWith('.internal')
    ) {
      return { 
        valid: false, 
        message: 'Security policy: Scanning localhost or internal network targets is prohibited.' 
      };
    }

    if (!host.includes('.')) {
      return { 
        valid: false, 
        message: 'Invalid domain name. Please specify a fully qualified public domain.' 
      };
    }

    return { valid: true, sanitized: parsed.href };
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    setError('');
    setSuccessMsg('');

    const validation = validateUrl(url);
    if (!validation.valid) {
      setError(validation.message);
      return;
    }

    setSuccessMsg(`URL verified: ${validation.sanitized}`);
    if (onScan) {
      onScan(validation.sanitized);
    }
  };

  const handleSelectPreset = (presetUrl) => {
    setUrl(presetUrl);
    setError('');
    setSuccessMsg('');
  };

  const handleClear = () => {
    setUrl('');
    setError('');
    setSuccessMsg('');
  };

  return (
    <div className="card p-5 sm:p-6">
      <div className="flex items-center gap-2.5 mb-1.5">
        <Globe className="w-4 h-4 text-forest flex-shrink-0" strokeWidth={1.8} aria-hidden="true" />
        <h2 className="section-title">
          Evaluate Public Website
        </h2>
      </div>
      <p className="section-desc mb-4">
        Enter the public URL of any government portal, educational platform, hospital website, or public service.
      </p>

      {/* URL Input Form */}
      <form onSubmit={handleSubmit} className="space-y-3.5" noValidate>
        <div>
          <label htmlFor="website-url-input" className="block text-2xs font-semibold uppercase tracking-wider text-ink-muted mb-1.5">
            Target Public Website URL <span className="text-critical-text">*</span>
          </label>
          <div className="relative">
            <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-ink-faint">
              <Globe className="w-4 h-4" strokeWidth={1.8} aria-hidden="true" />
            </div>

            <input
              id="website-url-input"
              type="url"
              value={url}
              onChange={(e) => {
                setUrl(e.target.value);
                if (error) setError('');
              }}
              placeholder="https://example.gov or https://portal.edu"
              aria-describedby={error ? "url-error-msg" : successMsg ? "url-success-msg" : undefined}
              aria-invalid={error ? "true" : "false"}
              disabled={isScanning}
              className={`block w-full pl-10 pr-28 h-11 text-sm rounded-md border transition-colors ${
                error 
                  ? 'border-critical-line bg-critical-bg text-critical-text focus:border-critical focus:ring-1 focus:ring-critical' 
                  : 'border-line bg-paper text-ink placeholder:text-ink-faint focus:border-forest focus:ring-1 focus:ring-forest'
              }`}
            />

            {url && !isScanning && (
              <button
                type="button"
                onClick={handleClear}
                aria-label="Clear URL input"
                className="absolute inset-y-0 right-28 flex items-center pr-2 text-ink-faint hover:text-ink transition-colors"
              >
                <X className="w-4 h-4" />
              </button>
            )}

            <button
              type="submit"
              disabled={isScanning || !url.trim()}
              className="absolute inset-y-1.5 right-1.5 px-4 bg-forest hover:bg-forest-700 active:bg-forest-800 disabled:opacity-50 text-white text-xs font-medium rounded transition-colors inline-flex items-center gap-1.5"
            >
              <Search className="w-3.5 h-3.5" aria-hidden="true" />
              <span>{isScanning ? 'Auditing...' : 'Scan Website'}</span>
            </button>
          </div>
        </div>

        {/* Validation Error Banner */}
        {error && (
          <div 
            id="url-error-msg"
            role="alert" 
            aria-live="polite"
            className="alert alert-error"
          >
            <AlertCircle className="w-4 h-4 text-critical mt-0.5 flex-shrink-0" aria-hidden="true" />
            <span className="font-medium text-critical-text">{error}</span>
          </div>
        )}

        {/* Validation Success Banner */}
        {successMsg && !error && (
          <div 
            id="url-success-msg"
            role="status"
            aria-live="polite"
            className="alert alert-success"
          >
            <CheckCircle2 className="w-4 h-4 text-passed mt-0.5 flex-shrink-0" aria-hidden="true" />
            <span className="font-medium text-passed-text">{successMsg}</span>
          </div>
        )}

        {/* Quick Test URL Presets */}
        <div className="pt-1 flex flex-wrap items-center gap-2 text-xs">
          <span className="text-ink-muted text-2xs uppercase tracking-wider font-medium">Quick Test Targets:</span>
          {sampleUrls.map((sample) => (
            <button
              key={sample.url}
              type="button"
              onClick={() => handleSelectPreset(sample.url)}
              className="px-2.5 py-1 rounded bg-sand hover:bg-[#E5E3DB] border border-line-soft text-ink-soft text-2xs font-medium transition-colors"
            >
              {sample.label}
            </button>
          ))}
        </div>
      </form>
    </div>
  );
}
