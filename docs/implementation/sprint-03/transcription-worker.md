# Transcription Background Worker (`TSK-009`)

**Implementation:** [`apps/api/app/worker/runner.py`](../../../apps/api/app/worker/runner.py), [`apps/api/app/services/transcription/whisper_runner.py`](../../../apps/api/app/services/transcription/whisper_runner.py)

---

## 1. Integration with PostgreSQL Queue (`NFR-012`)

- Extends `claim_next_job()` from `job_type == 'technical'` to `job_type IN ('technical', 'transcribe')`, while retaining `pg_advisory_xact_lock(7461002)` and the active `status = 'running'` check so heavy FFmpeg and `whisper.cpp` Metal workloads execute strictly sequentially (`max_concurrent_ml_jobs = 1`).
- Keeps zero PostgreSQL locks open during audio extraction and `whisper-cli` inference, updating `progress_stage` (`extracting_audio` -> `transcribing` -> `persisting`) and `progress_pct` via short keyed commits fenced by `(id, status='running', worker_id, attempt)`.
- Reuses `terminate_process_group()` (`SIGTERM` -> 1.5s -> `SIGKILL`) for deterministic `<3s` cancellation of active `whisper-cli` jobs and `recover_stale_jobs()` for `WORKER_CRASH_RECOVERED` startup recovery.
