# Sprint 1 — Implementation Report (`TSK-001` through `TSK-005`)

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Status:** Sprint 1 Complete (Not Production-Ready — M1 Foundation Slice Only)  

## 1. Executive Summary

Sprint 1 delivered a locally running, database-backed, tested application foundation for **ContentIQ Lab**:
- **Hardware & Environment Verified (`TSK-001`):** Apple M5, 16 GiB RAM, 186 GiB free disk, macOS 27.2.1, Python 3.14.6, Node v24.16.0, PostgreSQL 16.14, isolated `FFmpeg 7.0`/`FFprobe 7.0` (`static-ffmpeg`), and dedicated loopback ports (`127.0.0.1:5434` DB, `127.0.0.1:8000` API, `127.0.0.1:3001` Web).
- **Database & Migrations (`TSK-002`, `TSK-003`):** Implemented all 6 M1 entities (`creator_profiles`, `content_projects`, `edit_versions`, `time_logs`, `analysis_jobs`, `technical_observations`) with Alembic upgrade/downgrade verified on a disposable database.
- **Backend API & Media Integrity (`TSK-004`, `TSK-005`):** Implemented `/health`, `/overview`, `/profile`, `/projects` CRUD + dry-run/confirmed cascade delete, `/edits`, `/time-logs` CRUD (`7` Sprint 1 activity types, non-double-counted edit totals), non-destructive `.mp4`/`.mov` ingestion (local path + multipart upload), `ffprobe` validation, SHA-256 deduplication, `206` byte-range video streaming, and `127.0.0.1` Host/Origin security guards.
- **Frontend UI:** Built dark-theme responsive Next.js 15 UI with all 7 initial functional pages, zero fake analytics, genuine empty onboarding states, native `<dialog>` delete confirmation, and 0 Axe accessibility violations.

## 2. Sprint 1 Completion Criteria Audit

|Criterion | Status | Evidence |
|---|---|---|
| Application starts locally | **MET** | `./scripts/start_dev.sh`, `EVD-007` |
| Database migrations upgrade/rollback | **MET** | `EVD-003` (`test_migrations.py`) |
| Creator profile persists | **MET** | `EVD-004`, `EVD-006` |
| Project CRUD works | **MET** | `EVD-004`, `EVD-006` |
| Video ingestion works (`.mp4` & `.mov`) | **MET** | `EVD-004`, `EVD-006` |
| Video playback and seeking work | **MET** | `EVD-006` (`<video>` seek verified >= 1.4s) |
| Production time calculations correct | **MET** | `EVD-004`, `EVD-006` (`45m` -> `0.75h`, update/delete recompute) |
| Original media remains unchanged | **MET** | `EVD-004` (`TST-PRIV-001`), `EVD-006` (SHA-256 & `mtime` identical) |
| Implemented frontend actions work | **MET** | `EVD-005`, `EVD-006` |
| Relevant tests executed & passing | **MET** | 12 Pytest, 2 Vitest, 1 full 13-step Playwright + Axe E2E |
| Production readiness claimed? | **NO** | Explicitly M1 Foundation only; Sprint 2+ (`TSK-006`+) pending. |

## 3. Production Time Calculation Rules & Worked Example (`FR-003`)

- **Ownership Rule:** Time entries belong to `edit_versions` (`time_logs.edit_version_id`), never duplicated per platform publication.
- **Recomputation Rule:** Every `POST`, `PATCH`, or `DELETE` on `time_logs` atomically runs `SUM(duration_minutes)` for that `edit_version_id` into `edit_versions.logged_production_minutes`.
- **Worked Example (Cross-Edit & Future Cross-Post Isolation):**
  - Edit `v1` logs `30m` `research` + `90m` `editing` = `120m` (`2.00h`).
  - Edit `v2` (linked via `parent_edit_id = v1`) logs `45m` `editing` + `15m` `thumbnail_cover` = `60m` (`1.00h`).
  - Project total production time = `2.00h + 1.00h = 3.00h`. When Edit `v2` is published in M2 to both Instagram Reels and YouTube Shorts, its `1.00h` edit effort is counted **once**, never `2.00h`.
