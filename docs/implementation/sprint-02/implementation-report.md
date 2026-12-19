# Sprint 2 Implementation Report (`TSK-006`..`TSK-008`)

**Date:** 2026-12-19  
**Target Milestone:** Complete M1 Technical Core (`v0.2.0`)  
**Status:** Verified & Ready for M1 Release Gate (`v0.2.0`)

---

## 1. Objective & Scope Delivered

Sprint 2 delivers the complete offline FFmpeg technical intelligence pipeline for ContentIQ Lab without introducing deferred M2–M4 AI/ML or sync infrastructure (no Redis, Celery, Whisper, Ollama, `pgvector`, forecasting, or OAuth):

1. **`TSK-006` — Background Worker & FFmpeg Technical Engine:**
   - PostgreSQL `FOR UPDATE SKIP LOCKED` single-concurrency worker (`apps/api/app/worker/runner.py`) with advisory-lock claim serialization, heartbeats, stale job recovery, crash-safe observation purging, retry limits (`max_attempts=3`), and graceful shutdown.
   - Modular read-only FFmpeg/FFprobe analysers (`apps/api/app/services/analyzers/`) running single-pass audio (`asplit=2`: `silencedetect`, `ebur128=peak=sample+true`) and single-pass video (`split=2`: `blackdetect`, `scdet`), handling no-audio, silent, black, rotated, portrait/landscape, VFR, multi-audio, short, and malformed fixtures.
   - Complete Sprint 2 REST endpoints and Alembic migration `20261217_0002`, matching `docs/openapi.yaml` 100%.
2. **`TSK-007` — Interactive Video Analysis UI:**
   - Integrated technical QC panel (`TechnicalAnalysisPanel.tsx`), accessible synchronized timeline (`InteractiveTimeline.tsx`) with color + symbol markers and tooltips, clickable jump-to-timestamp observation cards, and upgraded `<video>` controls (`MediaWorkspace.tsx`: speed, volume, mute, keyboard shortcuts, unsupported preview codec banner) inside `/projects/[id]`.
3. **`TSK-008` — M1 Reliability, Benchmarks & Release Gate:**
   - 14/14 reproducible synthetic fixtures verified (`EVD-004`).
   - Apple M5 hardware benchmark: 60s 1080p clip analysed in **0.891s** mean (`RTF = 0.0149x`), clearing `NFR-004` (`<= 15.0s`) by >16x margin (`EVD-005`).
   - Full regression suites passed: 25/25 Pytest, Ruff 0 errors, Mypy 0 errors, 3/3 Vitest, Next.js production build, 2/2 Playwright E2E journeys (13-step Sprint 1 + 16-step Sprint 2) with 0 Axe WCAG 2.1 AA violations.

## 2. Starting Conditions & Interrupted Recovery Note

Execution resumed from interrupted Sprint 1 `v0.1.0` (`dfecb04`) / `task-539`. Recovery preserved all uncommitted TSK-006 work on `recovery/sprint-02-interrupted-execution` (`35ea356`), diagnosed and fixed a PostgreSQL `FOR UPDATE` row-lock self-deadlock in `recover_stale_jobs()` / `claim_next_job()`, a `Decimal` JSONB serialization error on `fps`, a `VARCHAR(64)` overflow on `detector_version`, and a macOS `PermissionError` in `terminate_process_group()` when reaping exiting process groups. See [recovery-report.md](./recovery-report.md) and [test-hang-investigation.md](./test-hang-investigation.md).
