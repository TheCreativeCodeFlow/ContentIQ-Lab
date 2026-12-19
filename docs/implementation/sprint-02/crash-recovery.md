# Crash Recovery, Fault Tolerance & Cache Cleanup Verification (`NFR-007`, `NFR-010`)

**Tests:** `tests/test_worker_and_analysis.py`  
**Evidence:** [`EVD-002-backend-pytest-ruff-mypy.txt`](../../evidence/checks/sprint-02/EVD-002-backend-pytest-ruff-mypy.txt), [`EVD-006-playwright-e2e-and-a11y.txt`](../../evidence/checks/sprint-02/EVD-006-playwright-e2e-and-a11y.txt)

---

## 1. Verified Recovery Scenarios

| Scenario | Test Coverage | Verified Result |
|---|---|---|
| **Worker `SIGKILL` mid-FFmpeg** | `test_real_subprocess_worker_sigkill_crash_recovery_and_db_resilience` | Real `python -m app.worker` subprocess killed via `SIGKILL` while analysing 45s 1080p clip; recovery worker detected dead worker PID, terminated orphan FFmpeg PGID, purged partial state, incremented `attempt=2`, and completed cleanly (`status=succeeded`). |
| **Stale heartbeat expiration** | `test_skip_locked_single_concurrency_and_stale_recovery` | Expired heartbeat (`-120s`) recovered deterministically (`WORKER_CRASH_RECOVERED`), purging partial observations and preventing duplicate writes (`uq_tech_obs_job_key`). |
| **Retry exhaustion (`max_attempts=3`)** | Worker `runner.py` stale/failure branches | Transitions cleanly to `failed_terminal` preventing infinite loops. |
| **Live user cancellation** | `test_mid_run_cancellation_kills_ffmpeg_and_leaves_no_orphan_processes`, `EVD-005` (`210ms`) | Terminates child FFmpeg PGID in `0.21s`, deletes `.tmp/{job_id}`, never exposes cancelled runs as completed. |
| **App/worker restart mid-session** | `sprint2_journey.spec.ts` Steps 14–15 | Restarting `uvicorn` + `app.worker` preserves all completed `analysis_jobs` and `technical_observations`. |
| **Project delete during active job** | `test_corrupted_media_and_project_delete_during_active_processing` | Signals `cancel_requested=true`, waits briefly for worker exit, cascades DB delete, removes `data/derived/{edit_id}`, leaves original creator file intact. |
| **Transient DB interruption** | `test_real_subprocess_worker_sigkill_crash_recovery_and_db_resilience` | `OperationalError` propagates cleanly out of single iteration without leaving partial DB mutations or orphaned locks; loop continues recovering cleanly on restore. |
