# Sprint 2 Retrospective

**Sprint:** Phase 1 — Sprint 2 (`TSK-006`..`TSK-008`)  
**Date:** 2026-12-19

---

## 1. What Went Well

- **Single-Pass `split`/`asplit` Performance:** Decoding audio (`asplit=2`) and video (`split=2`) once per job kept 60s 1080p technical analysis under **0.9s** on Apple M5 (`0.891s` mean vs `<= 15.0s` `NFR-004` target), eliminating multi-pass disk I/O and yielding `0` temp scratch bytes.
- **Root-Cause Diagnosis Under Recovery Mode:** Preserving uncommitted work on `recovery/sprint-02-interrupted-execution` before fixing anything, then using `pg_stat_activity`, `pg_locks`, and Python `faulthandler`, exposed an exact transaction/row-lock bug cleanly on the first bounded inspection run.
- **UI/Evidence Hygiene Catch:** Inspecting generated Playwright PNG screenshots before committing caught a subtle OS path exposure in the path input box and triggered a clean UX + security fix (`setLocalPath("")` after ingest).

## 2. Key Technical Lessons Carried Into Sprint 3

1. **Always Commit/Rollback After Any `SELECT` Calling `FOR UPDATE` on Early Return:** `recover_stale_jobs()` locking healthy `running` rows caused self-deadlocks across reused test/worker sessions. Separate read-only candidate scanning from targeted `FOR UPDATE SKIP LOCKED` updates.
2. **macOS `os.killpg` Raising `PermissionError` on Zombie Session Leaders:** Always catch both `ProcessLookupError` and `PermissionError` when terminating process groups created via `start_new_session=True`.
3. **Never Run Unbounded Multi-Test Suites Without Watchdogs:** Bound per-suite execution cleanly with `faulthandler` diagnostics and isolated worker step helpers (`run_once()`).
