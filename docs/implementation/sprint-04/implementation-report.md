# Sprint 4 Implementation Report (`TSK-011` & `TSK-012`)

**Release Version:** `v0.4.0`  
**Branch Integrated:** `feature/tsk-011-publications-and-csv` -> `develop` -> `main`  
**Milestone Context:** Sprint 4 delivers **Capability #3 (Publication Tracking, Dry-Run CSV Ingestion, Immutable Snapshots & Deterministic KPI Dashboard)** within M2. Capabilities `FR-015`–`FR-019` (`TSK-013`–`TSK-015`) remain intentionally deferred to Sprint 5+; M2 as a whole is NOT claimed complete yet.

---

## 1. Tasks Implemented

1. **Sprint 3 Reconciliation & Baseline Verification (`EVD-001`):**
   - Verified `EVD-004` (`0.0` EN WER with Samantha+Daniel cleanly concatenated) vs `EVD-005` `EVAL-EN-SIL-PAD` (`0.3333` normalized WER / `0.5556` raw WER due to `'Three'->'3'` & `'unindexed'->'an indexed'` on padded Daniel sample).
   - Documented forced vs auto language behavior on Hinglish clips and diagnosed the `HK-10` Devanagari `\bकल\b` regex boundary limitation without mutating archived Sprint 3 benchmark JSONs.

2. **Database Schema & Alembic `20261219_0004` (`EVD-002`):**
   - Added `publications` (with `account_label`, `external_post_id`, auto `manual_identity_key`, `published_timezone`, `format_type`, `status`, `packaging_minutes`, `metric_regime`, `is_demo`), `publication_revisions`, `import_batches` (staging `validation_token`, `file_sha256`, `mapping_sha256`, `idempotency_key`), and `metric_snapshots` (append-only, `row_payload_hash`, `is_active`, `supersedes_snapshot_id`).
   - Enforced partial unique active bucket index (`uq_active_snapshot_bucket WHERE is_active = true`) and payload deduplication (`uq_ms_pub_bucket_payload_hash`).

3. **Backend Services, KPI Engine & API Endpoints (`TSK-011` + `TSK-012`):**
   - `apps/api/app/services/metrics_calculator.py`: Exact synthetic KPI formulas (`7.5%`, `1.2%`, `60.0%`, `0.5%`, `6.0 /hr`; `120.0%` + `includes_replays_likely` on loops; null ER & Share Rate when `shares` missing while keeping Follower Conversion valid).
   - `apps/api/app/services/publication_service.py`: Publication CRUD + revision audit trail, timezone validation (`UTC`, `IANA`, `±HH:MM`), atomic snapshot ingestion/superseding, and platform-separated `/analytics/summary` aggregation deduplicating `EditVersion` hours across cross-posts (`2.0h` instead of `4.0h`).
   - `apps/api/app/services/csv_import_service.py`: Dry-run validation supporting UTF-8 BOM, quoted commas, `youtube_studio_csv`/`meta_business_csv` experimental warnings, spreadsheet formula injection rejection (`=`, `+`, `-`, `@`, `\t`), ambiguous `DD/MM` slash-date rejection, checksum-bound `STALE_PREVIEW` guard, `Idempotency-Key` commit deduplication, and `staged_rows_json` preview cleanup.
   - `apps/api/app/services/project_service.py`: Updated `compute_delete_impact` to report cascading `publications` and `metric_snapshots` counts before confirmed deletion (`FR-020`).

4. **Frontend Studio & `/analytics` Dashboard (`TSK-011` + `TSK-012` UI):**
   - Promoted `Performance & Imports` (`/analytics`) into `AppShell` primary navigation.
   - Built `PublicationsPanel.tsx` inside `/projects/[id]` with Create/Edit/Archive publication, Snapshot entry & correction form (`likes 60 -> 70`), and Immutable Snapshot Revision history table (`Active` vs `Superseded`).
   - Built `CsvImporterCard.tsx` and `/analytics` (`page.tsx`) with Workspace toggle (`personal` vs `demo`), Creator Goal banner, Platform & Age Bucket filters, Cross-Post Effort Deduplication summary, Platform-separated YouTube Shorts (`Views` vs `Engaged Views`) and Instagram Reels (`Views` vs `IG Reach`) KPI cards, interactive Post Publication Date SVG trend chart, accessible Drill-Down table (`responsive-table` pattern), and Excluded Publications ledger.

---

## 2. Verification Summary

- **Backend:** `38 passed` (`pytest`), `0` lint issues (`ruff`), `0` type errors (`mypy` across 60 files) — [EVD-003](../../evidence/checks/sprint-04/EVD-003-backend-pytest-ruff-mypy.txt) & [EVD-005](../../evidence/checks/sprint-04/EVD-005-full-regression-and-a11y.txt).
- **Canonical KPI Fixture Check:** `5/5` cases in `docs/examples/expected-calculations.json` + cross-post dedup check passed — [EVD-004](../../evidence/checks/sprint-04/EVD-004-kpi-and-csv-verification.json).
- **Frontend:** `next lint` passed, `tsc --noEmit` passed, `8/8` Vitest tests passed, `next build` built all 10 routes cleanly.
- **Playwright E2E + Axe:** All 4 suites (`sprint1`, `sprint2`, `sprint3`, `sprint4`) passed after final edits with `0` Axe violations on `/analytics` and `/projects/[id]` — [EVD-006](../../evidence/checks/sprint-04/EVD-006-e2e-summary.json).
- **Read Latency (`NFR-006` Baseline):** `GET /api/v1/analytics/summary` measured `1.59 ms` p95 across 25 samples on empty/small local DB (`<=300ms` threshold) — [EVD-007](../../evidence/checks/sprint-04/EVD-007-analytics-latency.json).
