# Investigation Report — Stalled Execution in `test_worker_and_analysis.py`

**Investigation Date (UTC):** 2026-12-19T01:22:30Z  
**Branch:** `feature/tsk-006-ffmpeg-worker`  
**Regression Evidence:** [EVD-REC-003-locks-and-stack.txt](../../evidence/checks/sprint-02/recovery/EVD-REC-003-locks-and-stack.txt), [EVD-REC-006-test3-faulthandler.txt](../../evidence/checks/sprint-02/recovery/EVD-REC-006-test3-faulthandler.txt), [EVD-REC-007-post-fix-worker-tests.txt](../../evidence/checks/sprint-02/recovery/EVD-REC-007-post-fix-worker-tests.txt)

---

## 1. Original Problem

During interrupted Sprint 2 execution (`task-539`), `pytest -v` completed `tests/test_analyzers_unit.py` (`4/4`) and failed twice in `tests/test_worker_and_analysis.py` (`FF`), then hung indefinitely on the 3rd test case (`test_skip_locked_single_concurrency_and_stale_recovery`) at 0% CPU.

## 2. Confirmed Root Causes & Supporting Evidence

1. **PostgreSQL Row-Lock Self-Deadlock in Worker Claim/Recovery Polling (Critical Hang Root Cause):**
   - **Evidence (`EVD-REC-003` & `EVD-REC-006`):** `pg_stat_activity` + `pg_locks` showed backend PID `29455` (`UPDATE analysis_jobs SET ...`) waiting on `Lock / transactionid` blocked by sibling backend PID `29456` (`idle in transaction`, last query `SELECT analysis_jobs.id FROM analysis_jobs WHERE analysis_jobs.status = $1 LIMIT $2`). `faulthandler` confirmed line 267 (`s1.commit()`) of `test_skip_locked_single_concurrency_and_stale_recovery` blocked indefinitely.
   - **Mechanism:** `recover_stale_jobs()` selected *all* rows with `status = 'running'` using `.with_for_update(skip_locked=True)` even when healthy and non-stale. When `claim_next_job(s2)` invoked `recover_stale_jobs(s2)` while `s1` already held a healthy running job, `s2` acquired a `FOR UPDATE` row lock on `j1`, saw `recovered == 0`, skipped `db.commit()`, saw `active_running is not None`, and returned `None` **without committing or rolling back `s2`**. Calling `s1.commit()` on `j1` in the same thread while `s2` remained open (`idle in transaction` holding `FOR UPDATE` on `j1`) caused an unrecoverable lock wait.
2. **`Decimal` JSONB Serialization Error (Secondary Failure):**
   - `_parse_fps()` returns `Decimal` for `EditVersion.fps` (`Numeric(6,3)`), and Python `round(Decimal(...), 3)` returns `Decimal`. Passing it into `analysis_jobs.summary_json` raised `TypeError: Object of type Decimal is not JSON serializable`.
3. **`detector_version` `VARCHAR(64)` Overflow (Secondary Failure):**
   - Storing the full 74-character `ffmpeg -version` copyright banner concatenated with `::ebur128` exceeded `technical_observations.detector_version VARCHAR(64)` (`psycopg.DataError`).

## 3. Solution Implemented & Files Modified

- [`apps/api/app/worker/runner.py`](../../../apps/api/app/worker/runner.py):
  - Changed `recover_stale_jobs()` to perform a **read-only candidate scan first**, acquire `FOR UPDATE SKIP LOCKED` *only* on confirmed stale job IDs, and **always** close/commit (`db.rollback()` when `0` stale, `db.commit()` after recovery).
  - Updated `claim_next_job()` to re-acquire `pg_advisory_xact_lock` after recovery commit and **always** call `db.commit()` before every `return None` path so no advisory or row lock ever leaks into caller sessions.
- [`apps/api/app/services/analyzers/probe.py`](../../../apps/api/app/services/analyzers/probe.py):
  - Converted `fps`, `avg_fps`, and `r_fps` with `float(...)` prior to `summary_json` persistence.
- [`apps/api/app/services/analyzers/pipeline.py`](../../../apps/api/app/services/analyzers/pipeline.py):
  - Extracted compact version tokens (`ffmpeg-7.0`, `ffprobe-7.0`) for `technical_observations.detector_version` while preserving full banners in `analysis_jobs.detector_versions_json`.

## 4. Regression Test & Execution Timing Comparison

- **Regression Test Added:** `tests/test_worker_and_analysis.py::test_claim_and_recover_release_row_locks_across_reused_sessions` explicitly opens two concurrent worker sessions (`s1`, `s2`), asserts `claim_next_job(s2)` and `recover_stale_jobs(s2)` release all locks immediately while `s1` updates the running row cleanly.
- **Before Fix:** Indefinite stall (`>45s` bounded watchdog timeout; `~37h` wall-clock stall prior to recovery) with `FF` failures on tests 1, 2, and 4.
- **After Fix:**
  - Stage A (`test_skip_locked_single_concurrency_and_stale_recovery`): **1.37s** pytest call (`1 passed`).
  - Stage B (all 5 tests in `tests/test_worker_and_analysis.py`): **2.62s** (`5 passed, 0 failed, 0 timed out`).
