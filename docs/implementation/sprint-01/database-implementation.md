# Sprint 1 — Database Implementation (`TSK-002` & `TSK-003`)

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Engine:** PostgreSQL `16.14` (`127.0.0.1:5434`, isolated data directory `./data/postgres/pgdata`)  
**Migration Tool:** Alembic `1.20.1` (`20261215_0001_m1_foundation.py`)  

## 1. Implemented M1 Entity-Relationship Diagram

```mermaid
erDiagram
    CREATOR_PROFILES ||--o{ CONTENT_PROJECTS : owns
    CONTENT_PROJECTS ||--o{ EDIT_VERSIONS : contains
    EDIT_VERSIONS ||--o{ EDIT_VERSIONS : parent_of
    EDIT_VERSIONS ||--o{ TIME_LOGS : tracks
    EDIT_VERSIONS ||--o{ ANALYSIS_JOBS : runs
    EDIT_VERSIONS ||--o{ TECHNICAL_OBSERVATIONS : produces
    ANALYSIS_JOBS ||--o{ TECHNICAL_OBSERVATIONS : emits
```

## 2. Implemented Tables, Constraints & Indexes

1. **`creator_profiles`:** `primary_goal` CHECK (`follower_growth`, `retention_depth`, `share_reach`), `weekly_budget_hours > 0`, `preferred_languages` (`TEXT[]`), UTC `created_at`/`updated_at`.
2. **`content_projects`:** `profile_id` FK (`ON DELETE CASCADE`), `content_group_id` UUID (for M4 leakage grouping), unique `slug`, `primary_language` CHECK (`en`, `hi`, `hinglish`), `description`, `is_demo`, indexes on `(is_demo, updated_at)` and `profile_id`.
3. **`edit_versions`:** `project_id` FK (`ON DELETE CASCADE`), `parent_edit_id` self-FK (`ON DELETE SET NULL`), unique `(project_id, version_number)`, `media_storage_mode` CHECK (`reference_readonly`, `managed_copy`, `metadata_only`), `file_sha256` index, non-negative `file_size_bytes` and `logged_production_minutes`, positive `duration_ms`, codec/resolution/FPS columns.
4. **`time_logs`:** `edit_version_id` FK (`ON DELETE CASCADE`), `activity_type` CHECK (`research`, `scriptwriting`, `recording`, `editing`, `thumbnail_cover`, `publishing`, `other`), `duration_minutes > 0`, index on `(edit_version_id, logged_at)`.
5. **`analysis_jobs` & `technical_observations`:** Schema and constraints provisioned in M1 (`idx_jobs_claimable` partial index `WHERE status IN ('queued', 'failed_retryable')`, `idx_tech_obs_edit_start`), ready for Sprint 2 worker execution.

## 3. Migration & Rollback Verification

Tested cleanly via `test_migrations.py` on disposable `contentiq_lab_test` (`downgrade base` -> `upgrade head` -> table inspection -> `downgrade base` -> clean verification -> `upgrade head`), leaving `contentiq_lab` untouched.
