import React, { useState, useEffect, useRef } from 'react';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import DashboardPage from './pages/DashboardPage';
import ScannerPage from './pages/ScannerPage';
import HistoryPage from './pages/HistoryPage';
import AboutPage from './pages/AboutPage';
import ScanResultsView from './components/ScanResultsView';
import ScanProgressModal from './components/ScanProgressModal';
import {
  checkHealth,
  startScan,
  getScanProgress,
  getScanHistory,
  getScanDetails,
} from './services/api';
import { AlertCircle, X, Loader2 } from 'lucide-react';

function createJobId() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `scan-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export default function App() {
  const [currentTab, setCurrentTab] = useState('dashboard');
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState(null);
  const [loadingHealth, setLoadingHealth] = useState(true);

  // Real scan state
  const [isScanning, setIsScanning] = useState(false);
  const [isLoadingDetails, setIsLoadingDetails] = useState(false);
  const [activeScanUrl, setActiveScanUrl] = useState('');
  const [progressState, setProgressState] = useState(null);
  const [currentScanResult, setCurrentScanResult] = useState(null);
  const [scanError, setScanError] = useState(null);
  const [scans, setScans] = useState([]);

  const scanAbortRef = useRef(null);
  const pollTimerRef = useRef(null);

  const stopPolling = () => {
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  };

  const fetchHealth = async () => {
    setLoadingHealth(true);
    try {
      const data = await checkHealth();
      setHealth(data);
    } catch {
      setHealth({ status: 'offline', database_connected: false });
    } finally {
      setLoadingHealth(false);
    }
  };

  const loadHistory = async () => {
    try {
      const historyData = await getScanHistory();
      if (Array.isArray(historyData)) {
        setScans(historyData);
      }
    } catch (err) {
      console.warn('Could not load scan history:', err);
    }
  };

  useEffect(() => {
    fetchHealth();
    loadHistory();
    const interval = setInterval(fetchHealth, 60000);
    return () => {
      clearInterval(interval);
      stopPolling();
      if (scanAbortRef.current) {
        scanAbortRef.current.abort();
      }
    };
  }, []);

  const handleStartScan = async (url, wcagLevel = 'AA') => {
    // Prevent duplicate concurrent scan requests from the UI
    if (isScanning) return;

    const jobId = createJobId();
    const controller = new AbortController();
    scanAbortRef.current = controller;

    setIsScanning(true);
    setActiveScanUrl(url);
    setScanError(null);
    setCurrentScanResult(null);
    setProgressState({
      job_id: jobId,
      stage: 'initializing_browser',
      completed_stages: [],
      status: 'running',
      detail: 'Validating target URL and preparing browser context...',
      ai_slow: false,
    });

    // Poll actual backend stage transitions every 350ms
    stopPolling();
    pollTimerRef.current = setInterval(async () => {
      const state = await getScanProgress(jobId);
      if (state) {
        setProgressState(state);
      }
    }, 350);

    try {
      const result = await startScan(url, wcagLevel, jobId, controller.signal);
      stopPolling();
      setProgressState({
        job_id: jobId,
        stage: 'completed',
        completed_stages: [
          'initializing_browser',
          'loading_webpage',
          'preparing_analysis',
          'running_axe',
          'processing_violations',
          'saving_results',
          'generating_remediation',
          'completed',
        ],
        status: 'completed',
        detail: 'Accessibility evaluation ready.',
        ai_slow: false,
      });
      setCurrentScanResult(result);
      setCurrentTab('results');
      setActiveScanUrl('');
      loadHistory();
    } catch (err) {
      stopPolling();
      if (err?.canceled) {
        setActiveScanUrl('');
        setScanError(null);
      } else {
        const msg = err?.detail || err?.message || 'Failed to complete accessibility evaluation';
        setScanError(msg);
      }
    } finally {
      stopPolling();
      scanAbortRef.current = null;
      setIsScanning(false);
    }
  };

  const handleCancelScan = () => {
    if (scanAbortRef.current) {
      scanAbortRef.current.abort();
      scanAbortRef.current = null;
    }
    stopPolling();
    setIsScanning(false);
    setActiveScanUrl('');
    setProgressState(null);
    setScanError(null);
  };

  const handleBackToDashboard = () => {
    setCurrentScanResult(null);
    setCurrentTab('dashboard');
  };

  const handleNewScan = () => {
    setCurrentScanResult(null);
    setCurrentTab('scanner');
  };

  const handleViewScanDetails = async (scanId) => {
    if (isLoadingDetails || isScanning) return;
    setIsLoadingDetails(true);
    setScanError(null);
    try {
      const details = await getScanDetails(scanId);
      setCurrentScanResult(details);
      setCurrentTab('results');
    } catch (err) {
      setScanError('Failed to load audit details: ' + (err?.detail || err?.message || 'Unknown error'));
    } finally {
      setIsLoadingDetails(false);
    }
  };

  const renderActivePage = () => {
    if (currentTab === 'results' && currentScanResult) {
      return (
        <ScanResultsView
          result={currentScanResult}
          onBack={handleBackToDashboard}
          onNewScan={handleNewScan}
        />
      );
    }

    switch (currentTab) {
      case 'dashboard':
        return (
          <DashboardPage
            scans={scans}
            onNavigateToScan={() => setCurrentTab('scanner')}
            onStartScan={handleStartScan}
            onViewScanDetails={handleViewScanDetails}
            isScanning={isScanning}
          />
        );
      case 'scanner':
        return (
          <ScannerPage
            onStartScan={handleStartScan}
            isScanning={isScanning}
          />
        );
      case 'history':
        return (
          <HistoryPage
            scans={scans}
            onNavigateToScan={() => setCurrentTab('scanner')}
            onViewScanDetails={handleViewScanDetails}
            onRefreshHistory={loadHistory}
          />
        );
      case 'about':
        return <AboutPage />;
      default:
        return (
          <DashboardPage
            scans={scans}
            onNavigateToScan={() => setCurrentTab('scanner')}
            onStartScan={handleStartScan}
            onViewScanDetails={handleViewScanDetails}
            isScanning={isScanning}
          />
        );
    }
  };

  return (
    <div className="min-h-screen bg-canvas flex font-sans text-ink">
      {/* Skip to Main Content Link for Keyboard Accessibility */}
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 z-[60] bg-forest text-white px-4 py-2 rounded-md text-sm font-medium shadow-overlay"
      >
        Skip to main content
      </a>

      {/* Responsive Navigation Sidebar */}
      <Sidebar
        currentTab={currentTab}
        setCurrentTab={(tab) => {
          if (currentTab === 'results') setCurrentScanResult(null);
          setCurrentTab(tab);
        }}
        mobileOpen={mobileOpen}
        setMobileOpen={setMobileOpen}
        health={health}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col lg:pl-60 min-w-0">
        {/* Top Header */}
        <Header
          currentTab={currentTab}
          setCurrentTab={(tab) => {
            if (currentTab === 'results') setCurrentScanResult(null);
            setCurrentTab(tab);
          }}
          setMobileOpen={setMobileOpen}
          health={health}
          refreshHealth={fetchHealth}
          loadingHealth={loadingHealth}
        />

        {/* Subtle loading bar when opening an existing saved report */}
        {isLoadingDetails && (
          <div className="mx-4 sm:mx-6 lg:mx-10 mt-4 px-4 py-2.5 rounded-md border border-line bg-paper text-xs text-ink-soft inline-flex items-center gap-2 self-start">
            <Loader2 className="w-3.5 h-3.5 animate-spin text-forest" aria-hidden="true" />
            <span>Loading saved audit report...</span>
          </div>
        )}

        {/* Global Error Banner if scan fails */}
        {scanError && !activeScanUrl && (
          <div
            role="alert"
            aria-live="polite"
            className="alert alert-error mx-4 sm:mx-6 lg:mx-10 mt-4 justify-between"
          >
            <div className="flex items-start gap-3">
              <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" aria-hidden="true" />
              <div>
                <strong className="font-semibold block">Evaluation failed</strong>
                <span className="text-ink-soft">{scanError}</span>
              </div>
            </div>
            <button
              onClick={() => setScanError(null)}
              className="icon-btn w-7 h-7 -mr-1 -mt-0.5 text-critical-text hover:bg-critical-line/40"
              aria-label="Dismiss error"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        )}

        {/* Real-Time Backend Scan Progress Modal */}
        <ScanProgressModal
          isOpen={isScanning || Boolean(scanError && activeScanUrl)}
          url={activeScanUrl}
          error={scanError}
          progressState={progressState}
          onCancel={handleCancelScan}
          onDismissError={() => {
            setScanError(null);
            setIsScanning(false);
            setActiveScanUrl('');
            setProgressState(null);
          }}
        />

        {/* Page Body */}
        <main
          id="main-content"
          className="flex-1 px-4 py-8 sm:px-6 lg:px-10 lg:py-10 max-w-[1280px] w-full mx-auto focus:outline-none"
          tabIndex={-1}
        >
          {renderActivePage()}
        </main>

        {/* Footer */}
        <footer className="border-t border-line py-5 mt-auto">
          <div className="max-w-[1280px] mx-auto px-4 sm:px-6 lg:px-10 flex flex-col sm:flex-row items-center justify-between text-xs text-ink-muted gap-2">
            <div>
              <span className="font-medium text-ink-soft">AccessPulse</span> · Digital accessibility evaluation and remediation
            </div>
            <div>WCAG 2.2 Level A / AA</div>
          </div>
        </footer>
      </div>
    </div>
  );
}
