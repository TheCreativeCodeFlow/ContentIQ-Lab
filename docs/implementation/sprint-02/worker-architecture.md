# Background Worker Architecture (`TSK-006`)

**Implementation:** [`apps/api/app/worker/runner.py`](../../../apps/api/app/worker/runner.py), [`apps/api/app/worker/__main__.py`](../../../apps/api/app/worker/__main__.py)  
**Scripts:** [`scripts/start_dev.sh`](../../../scripts/start_dev.sh), [`scripts/stop_dev.sh`](../../../scripts/stop_dev.sh)

---

## 1. Design Decisions & PostgreSQL Queue Mechanics

ContentIQ Lab executes heavy local media analysis via PostgreSQL 16 instead of Redis/Celery (`ADR-001`), minimizing background memory footprint on 16 GiB Apple Silicon.

1. **Advisory-Serialized Single-Concurrency Claiming:**
   - Before querying claimable rows, `claim_next_job()` acquires `pg_advisory_xact_lock(7461002)` for the duration of the short claim transaction.
   - Runs `recover_stale_jobs()`, re-acquires the xact lock, checks whether any `analysis_jobs.status = 'running'` row exists, and if idle claims the oldest `('queued', 'failed_retryable')` technical job via `ORDER BY created_at ASC LIMIT 1 FOR UPDATE SKIP LOCKED`.
   - Every early return (`active_running` busy or queue empty) calls `db.commit()` / `db.rollback()` so **zero** row or advisory locks remain open.
2. **Short Transaction Discipline:**
   - Database sessions open **only** for: (a) claiming the job (`<2ms`), (b) updating heartbeats/progress (~2s ticks, outside any row locks via keyed `UPDATE ... WHERE id=:id AND status='running' AND worker_id=:wid AND attempt=:att`), and (c) atomic final persistence (`DELETE` any prior observations for `job_id`, insert new observations, mark `succeeded`).
   - During FFmpeg decode/filtering, zero PostgreSQL locks are held.
3. **Stale Worker Fencing:**
   - Progress updates and final writes include `worker_id` + `attempt` ownership predicates. If another worker recovered the job while the old process stalled, `rowcount == 0` forces the stale worker to discard its results.
4. **Process-Group Subprocess Safety:**
   - `run_controlled_ffmpeg()` spawns FFmpeg with `start_new_session=True`, explicit argument arrays (`shell=False`), `-protocol_whitelist file,pipe`, bounded 1 MiB stderr drain thread, and `-progress pipe:1` reader thread.
   - Cancellation or timeout terminates the entire process group via `os.killpg(pgid, SIGTERM)` -> 1.5s grace -> `SIGKILL`, catching macOS zombie `(ProcessLookupError, PermissionError)` safely.
5. **Startup & Shutdown Integration:**
   - `scripts/start_dev.sh` starts `.venv/bin/python -m app.worker` logging PID to `data/logs/worker.pid`.
   - On `SIGTERM` / `SIGINT`, active FFmpeg subprocess groups are killed immediately and interrupted jobs transition to `failed_retryable` (`attempt += 1`) for automatic restart recovery.
