"""
Thread-safe in-memory scan progress tracker.
Exposes real backend execution stages to the frontend so progress indicators
reflect genuine backend transitions rather than fabricated timers.
"""
import time
import threading
from typing import Dict, Any, List, Optional

ORDERED_STAGES: List[Dict[str, str]] = [
    {"id": "initializing_browser", "label": "Initializing browser"},
    {"id": "loading_webpage", "label": "Loading webpage"},
    {"id": "preparing_analysis", "label": "Preparing accessibility analysis"},
    {"id": "running_axe", "label": "Running axe-core checks"},
    {"id": "processing_violations", "label": "Processing accessibility violations"},
    {"id": "saving_results", "label": "Saving scan results"},
    {"id": "generating_remediation", "label": "Generating remediation guidance"},
    {"id": "completed", "label": "Completed"},
]

_STAGE_INDEX = {s["id"]: idx for idx, s in enumerate(ORDERED_STAGES)}
_TTL_SECONDS = 900  # Keep finished job records for 15 minutes max


class ScanProgressTracker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: Dict[str, Dict[str, Any]] = {}

    def _prune_locked(self, now: float) -> None:
        expired = [
            jid for jid, data in self._jobs.items()
            if (now - data["updated_at"]) > _TTL_SECONDS
        ]
        for jid in expired:
            del self._jobs[jid]

    def start(self, job_id: Optional[str], url: str) -> None:
        if not job_id:
            return
        now = time.time()
        with self._lock:
            self._prune_locked(now)
            self._jobs[job_id] = {
                "job_id": job_id,
                "url": url,
                "stage": "initializing_browser",
                "completed_stages": [],
                "status": "running",
                "detail": "Validating target URL and preparing browser context...",
                "ai_slow": False,
                "error": None,
                "started_at": now,
                "updated_at": now,
                "timings": {},
            }

    def update(
        self,
        job_id: Optional[str],
        stage: str,
        detail: Optional[str] = None,
        ai_slow: Optional[bool] = None,
        timings: Optional[Dict[str, Any]] = None,
    ) -> None:
        if not job_id:
            return
        now = time.time()
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            # Mark all prior stages strictly before the new stage as completed
            new_idx = _STAGE_INDEX.get(stage)
            if new_idx is not None:
                job["completed_stages"] = [s["id"] for s in ORDERED_STAGES[:new_idx]]
            job["stage"] = stage
            if detail is not None:
                job["detail"] = detail
            if ai_slow is not None:
                job["ai_slow"] = ai_slow
            if timings:
                job["timings"].update(timings)
            if stage == "completed":
                job["status"] = "completed"
                job["completed_stages"] = [s["id"] for s in ORDERED_STAGES]
            job["updated_at"] = now

    def fail(self, job_id: Optional[str], error: str) -> None:
        if not job_id:
            return
        now = time.time()
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            job["status"] = "failed"
            job["error"] = error
            job["detail"] = error
            job["updated_at"] = now

    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            return {
                "job_id": job["job_id"],
                "url": job["url"],
                "stage": job["stage"],
                "completed_stages": list(job["completed_stages"]),
                "status": job["status"],
                "detail": job["detail"],
                "ai_slow": job["ai_slow"],
                "error": job["error"],
                "elapsed_s": round(max(0.0, time.time() - job["started_at"]), 1),
                "timings": dict(job["timings"]),
            }


scan_progress = ScanProgressTracker()
