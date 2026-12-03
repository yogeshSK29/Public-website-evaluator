import React, { useEffect, useState } from 'react';
import { Check, AlertCircle, X, Clock } from 'lucide-react';

const STAGES = [
  { id: 'initializing_browser', title: 'Initializing browser', desc: 'Validating URL and preparing isolated Chromium context' },
  { id: 'loading_webpage', title: 'Loading webpage', desc: 'Navigating to the target URL and loading the document' },
  { id: 'preparing_analysis', title: 'Preparing accessibility analysis', desc: 'Confirming DOM readiness and injecting axe-core' },
  { id: 'running_axe', title: 'Running axe-core checks', desc: 'Evaluating page markup against WCAG 2.2 criteria' },
  { id: 'processing_violations', title: 'Processing accessibility violations', desc: 'Structuring detected issues and calculating compliance score' },
  { id: 'saving_results', title: 'Saving scan results', desc: 'Persisting evaluation findings to the database' },
  { id: 'generating_remediation', title: 'Generating remediation guidance', desc: 'Preparing AI or curated WCAG 2.2 remediation advice' },
  { id: 'completed', title: 'Completed', desc: 'Accessibility evaluation ready to review' },
];

export default function ScanProgressModal({
  isOpen,
  url,
  error,
  progressState,
  onCancel,
  onDismissError,
}) {
  const [elapsedSec, setElapsedSec] = useState(0);

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        if (error && onDismissError) {
          onDismissError();
        } else if (onCancel) {
          onCancel();
        }
      }
    };

    if (isOpen) {
      window.addEventListener('keydown', handleKeyDown);
    }
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, error, onCancel, onDismissError]);

  useEffect(() => {
    if (!isOpen) {
      setElapsedSec(0);
      return;
    }
    if (error || progressState?.status === 'completed') {
      return;
    }

    const timer = setInterval(() => {
      setElapsedSec((prev) => prev + 1);
    }, 1000);

    return () => clearInterval(timer);
  }, [isOpen, error, progressState?.status]);

  if (!isOpen) return null;

  const activeStageId = progressState?.stage || 'initializing_browser';
  const completedSet = new Set(progressState?.completed_stages || []);
  const activeStageIndex = Math.max(
    0,
    STAGES.findIndex((s) => s.id === activeStageId)
  );
  const completedCount = completedSet.size;
  const isAiSlow = Boolean(progressState?.ai_slow && activeStageId === 'generating_remediation');
  const liveDetail = progressState?.detail || STAGES[activeStageIndex]?.desc;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="scan-modal-title"
      aria-describedby="scan-modal-desc"
      className="overlay"
    >
      <div className="dialog max-w-lg text-left">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 px-6 pt-6 pb-4">
          <div className="min-w-0">
            <div className="eyebrow mb-1.5">
              {error ? 'Scan stopped' : progressState?.status === 'completed' ? 'Scan completed' : 'Scan in progress'}
            </div>
            <h2 id="scan-modal-title" className="text-lg font-semibold text-ink tracking-tight">
              {error ? 'The evaluation could not complete' : 'Auditing web accessibility'}
            </h2>
            <p id="scan-modal-desc" className="text-xs text-ink-muted truncate max-w-[340px] font-mono mt-1">
              {url}
            </p>
          </div>

          {!error && onCancel && (
            <button
              type="button"
              onClick={onCancel}
              className="btn btn-sm btn-ghost -mr-2"
              aria-label="Cancel current audit"
            >
              Cancel
            </button>
          )}
        </div>

        {/* Real Step Status Header (No Fabricated Percentages) */}
        {!error && (
          <div className="px-6 pb-2">
            <div className="flex items-center justify-between text-xs text-ink-muted mb-2">
              <span className="font-medium text-ink-soft">
                Stage {Math.min(activeStageIndex + 1, STAGES.length)} of {STAGES.length}
                {completedCount > 0 && ` · ${completedCount} completed`}
              </span>
              <span className="font-mono tabular-nums inline-flex items-center gap-1">
                <Clock className="w-3 h-3 text-ink-faint" aria-hidden="true" />
                {elapsedSec}s
              </span>
            </div>
            {/* Discrete step indicator segments reflecting actual completed stages */}
            <div className="grid grid-cols-8 gap-1" aria-hidden="true">
              {STAGES.map((stage) => {
                const isDone = completedSet.has(stage.id);
                const isCurrent = !isDone && stage.id === activeStageId;
                return (
                  <div
                    key={stage.id}
                    className={`h-1 rounded-sm transition-colors duration-200 ${
                      isDone
                        ? 'bg-forest-500'
                        : isCurrent
                        ? 'bg-forest'
                        : 'bg-sand'
                    }`}
                  />
                );
              })}
            </div>
          </div>
        )}

        {/* Real Backend Stages List */}
        <ol className="px-6 py-4 space-y-0" aria-live="polite">
          {STAGES.map((stage, i) => {
            const isCompleted = completedSet.has(stage.id);
            let status = 'pending';
            if (error) {
              if (isCompleted) status = 'completed';
              else if (stage.id === activeStageId) status = 'failed';
            } else {
              if (isCompleted) status = 'completed';
              else if (stage.id === activeStageId) status = 'active';
            }
            const isLast = i === STAGES.length - 1;

            return (
              <li key={stage.id} className="relative flex gap-3 pb-3 last:pb-0">
                {!isLast && (
                  <span
                    className={`absolute left-[8px] top-5 bottom-0 w-px ${
                      status === 'completed' ? 'bg-forest-200' : 'bg-line'
                    }`}
                    aria-hidden="true"
                  />
                )}
                <div className="relative mt-0.5 flex-shrink-0 w-[17px] h-[17px] flex items-center justify-center">
                  {status === 'completed' && (
                    <span
                      className="w-[17px] h-[17px] rounded-full bg-forest-500 text-white flex items-center justify-center"
                      aria-label="Completed"
                    >
                      <Check className="w-2.5 h-2.5" strokeWidth={3} />
                    </span>
                  )}
                  {status === 'active' && (
                    <span
                      className="w-[17px] h-[17px] rounded-full border-2 border-forest-100 border-t-forest animate-spin"
                      aria-label="In progress"
                    />
                  )}
                  {status === 'failed' && (
                    <span
                      className="w-[17px] h-[17px] rounded-full bg-critical-text text-white flex items-center justify-center"
                      aria-label="Failed at this stage"
                    >
                      <X className="w-2.5 h-2.5" strokeWidth={3} />
                    </span>
                  )}
                  {status === 'pending' && (
                    <span
                      className="w-[17px] h-[17px] rounded-full border border-line bg-paper"
                      aria-label="Pending"
                    />
                  )}
                </div>

                <div className="flex-1 min-w-0">
                  <div
                    className={`text-[13px] leading-5 ${
                      status === 'active'
                        ? 'text-forest font-semibold'
                        : status === 'completed'
                        ? 'text-ink-soft font-medium'
                        : status === 'failed'
                        ? 'text-critical-text font-semibold'
                        : 'text-ink-muted font-normal'
                    }`}
                  >
                    {stage.title}
                  </div>
                  {status === 'active' && (
                    <div className="text-xs text-ink-muted leading-snug mt-0.5">
                      {liveDetail}
                    </div>
                  )}
                </div>
              </li>
            );
          })}
        </ol>

        {/* Explicit notice if AI remediation is taking extra time */}
        {!error && isAiSlow && (
          <div className="mx-6 mb-4 rounded-md border border-bronze-100 bg-bronze-50 px-3.5 py-2.5 text-xs text-bronze-700 leading-relaxed">
            <strong className="font-semibold">Accessibility results are already saved.</strong>{' '}
            Gemini AI remediation is taking extra time — if it exceeds the time limit, curated WCAG 2.2 guidance will be applied automatically.
          </div>
        )}

        {/* Footer */}
        {error ? (
          <div className="px-6 pb-6 space-y-4">
            <div className="alert alert-error">
              <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" aria-hidden="true" />
              <p className="leading-relaxed text-ink-soft">{error}</p>
            </div>
            <div className="flex justify-end">
              <button type="button" onClick={onDismissError} className="btn btn-secondary">
                Close and review
              </button>
            </div>
          </div>
        ) : (
          <div className="px-6 py-3 border-t border-line-soft bg-canvas rounded-b-lg">
            <p className="text-xs text-ink-muted">
              Stages update directly from the backend audit pipeline as each step completes.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
