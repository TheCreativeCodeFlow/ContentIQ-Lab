# Sprint 5 Implementation Report (`v0.5.0` — M2 MVP Completion)

**Date:** 2026-12-19  
**Branch:** `feature/tsk-013-cohorts-and-followups` -> `develop` -> `main` (`v0.5.0`)  

## 1. Executive Summary

Sprint 5 closes the **M2 5-Capability MVP Decision Loop** (`FR-015` through `FR-019`) and resolves all four follow-up items identified in Sprint 4 (`v0.4.0`):

1. **Sprint 4 Follow-Ups Resolved (`EVD-001`, `EVD-002`):**
   - Fixed the `HK-10` Devanagari word-boundary regex bug in `apps/api/app/services/hook_analyzer.py` (`_DEV_WORD_CLASS` excludes Devanagari dandas `U+0964–U+0965`), raising 10-case hook rule precision from `0.7692` to `0.8333` (`FP: 3 -> 2`, `recall: 1.0`).
   - Replaced `uq_ms_pub_bucket_payload_hash` with partial unique index `uq_ms_active_pub_bucket_payload_hash (WHERE is_active = true)` in Alembic `20261219_0005` so deliberate `A -> B -> A` snapshot restorations succeed cleanly with a `correction_reason` or newer `captured_at` while unreasoned identical stale replays remain blocked (`409 STALE_SNAPSHOT_REPLAY` on manual; `skipped_duplicate` on CSV).
   - Disclosed Instagram Follows vs YouTube Subscribers Gained cross-platform audience overlap and separated packaging effort (`platform_packaging_hours`) from shared edit effort (`unique_production_hours`) on both backend `effort_dedup_summary` and `/analytics`.
   - Added expired (`expires_at < now`) and abandoned CSV validation preview purge cleanly in `apps/api/app/services/csv_import_service.py`.
2. **Same-Age Cohort Comparator (`TSK-013`, `FR-015`):** Built `cohort_service.py`, `cohorts.py` routes, and interactive `/compare` workspace with strict platform + metric_regime + age-bucket isolation, `content_group_id` sibling deduplication, R-7 median/Q1/Q3/IQR alongside pooled rates, full included & excluded audit ledgers, and one-click rule recommendation generation.
3. **Rule Recommendations & Experiment Lab (`TSK-014`, `FR-016`, `FR-017`):** Built `experiment_service.py`, `experiments.py` routes, and `/experiments` workspace with decision gating (`accepted`/`modified`/`rejected`/`deferred`), cold-start manual hypothesis support, pre-launch plan locking (`locked_plan_json`, `409 PLAN_LOCKED`), adherence tracking separate from acceptance (`suggestion_implemented`), confounder detection (`topic_shift`, `duration_shift`), versioned evaluations (`v1`, `v2`...), and automatic `is_stale = true` invalidation when underlying snapshots change.
4. **Weekly 6-Hour Planner & Portable Reports (`TSK-015`, `FR-018`, `FR-019`):** Built `planner_service.py`, `report_service.py`, `planner_reports.py`, `/planner`, and `/reports` with non-blocking capacity overrun warnings, shared-edit production deduplication across cross-posted publications, carry-over across weeks, HTML/Markdown injection escaping, UTF-8 Devanagari preservation, null-preserving JSON (`sprint5-report-v1`), and internal filesystem path stripping.
5. **1,000-Publication Scale Benchmark (`NFR-006`):** Verified `GET /api/v1/analytics/summary` at `82.970 ms` p95 (`8` SQL queries) and `POST /api/v1/comparisons/cohort` at `109.911 ms` p95 (`15` SQL queries) against a deterministic 1,000-publication dataset in `contentiq_lab_test`, well below the `300.0 ms` p95 target (`EVD-004`).

## 2. Hard Scope Compliance Verification

- **M3 Deferred Features:** Ollama / RAG assistant (`/assistant`), comment sentiment clustering (`FR-021`, `FR-022`), and `pgvector` remain disabled (`Grounded Assistant M3` locked in UI nav).
- **M4 Deferred Features:** Live OAuth (`ENABLE_LIVE_API_SYNC=false`, `FR-023`) and ML Forecasting (`ENABLE_FORECASTING=false`, `FR-024`) remain disabled.
- **Zero Artificial Confidence / Viral Scores:** Neither recommendations nor experiments output virality scores or causal promises.
