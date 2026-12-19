# ContentIQ Lab — Database Schema, Integrity & Migration Specification

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Status:** Draft for Review (Pre-Implementation)  
**Purpose:** Define the PostgreSQL relational schema, ER diagram, data dictionary, anti-double-counting constraints, indexes, Alembic migration/rollback strategy, retention rules, and reference SQL queries.  
**Dependencies:** [02-SRS.md](./02-SRS.md), [04-Modules.md](./04-Modules.md), [11-Data-and-Evaluation.md](./11-Data-and-Evaluation.md), [claims.csv](./evidence/claims.csv)  

---

## 1. Core Modeling Principles

1. **Strict Entity Separation (`BR-01`):** Separate `content_projects` (creative concept & `content_group_id` for leakage-safe ML splits `[CLM-028]`), `edit_versions` (exported media file + `production_hours`), `publications` (platform posting), and `metric_snapshots` (time-stamped measurements at a post age).
2. **Zero Double-Counting (`CLM-007`):**
   - **Shared Production Hours:** `production_hours` lives on `edit_versions` (derived from `time_logs`), NOT duplicated per cross-posted `publication`. Optional platform-specific packaging effort (`packaging_minutes`) lives on `publications` (`BR-01`).
   - **Repeated / Late Snapshots (`CLM-012`):** `metric_snapshots` is append-only with `(publication_id, age_bucket_hours)` partial unique active index `WHERE is_active = TRUE`. A re-import of identical data is skipped via `row_payload_hash`; a newer late update (e.g., after Meta's 48h lag) marks the old snapshot `is_active = FALSE` and sets `supersedes_snapshot_id`.
3. **Platform Metric Isolation (`CLM-016`, `CLM-018`):** `metric_snapshots` stores platform-specific nullable columns cleanly (`ig_saved`, `ig_reach`, `ig_reels_skip_rate`, `yt_engaged_views`, `yt_stayed_to_watch_pct`, `metric_regime`) rather than conflating them.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    CREATOR_PROFILES ||--o{ CONTENT_PROJECTS : owns
    CREATOR_PROFILES ||--o{ WEEKLY_PLANS : schedules
    CONTENT_PROJECTS ||--o{ EDIT_VERSIONS : contains
    EDIT_VERSIONS ||--o{ TIME_LOGS : tracks
    EDIT_VERSIONS ||--o{ ANALYSIS_JOBS : runs
    EDIT_VERSIONS ||--o{ TECHNICAL_OBSERVATIONS : produces
    EDIT_VERSIONS ||--o{ TRANSCRIPTS : has
    TRANSCRIPTS ||--o{ TRANSCRIPT_SEGMENTS : splits_into
    EDIT_VERSIONS ||--o{ HOOK_ANALYSES : evaluates
    HOOK_ANALYSES ||--o{ HOOK_SUGGESTIONS : proposes
    EDIT_VERSIONS ||--o{ PUBLICATIONS : exported_to
    PUBLICATIONS ||--o{ PUBLICATION_REVISIONS : revises
    IMPORT_BATCHES ||--o{ METRIC_SNAPSHOTS : ingests
    PUBLICATIONS ||--o{ METRIC_SNAPSHOTS : measured_at
    PUBLICATIONS ||--o{ AUDIENCE_COMMENTS : receives
    EDIT_VERSIONS ||--o{ RECOMMENDATIONS : generates
    RECOMMENDATIONS ||--o| EXPERIMENTS : initiates
    EXPERIMENTS ||--o{ EXPERIMENT_OUTCOMES : evaluates
    WEEKLY_PLANS ||--o{ PLANNED_TASKS : contains
    CONTENT_PROJECTS ||--o{ PLANNED_TASKS : targets
```

---

## 3. Data Dictionary (Key Tables & Constraints)

### 3.1 `creator_profiles` (M1)
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK` | Single active profile in M1–M3 (`NFR-002`) |
| `display_name` | `VARCHAR(120)` | `NOT NULL` | Creator label |
| `primary_goal` | `VARCHAR(32)` | `NOT NULL CHECK IN ('follower_growth','retention_depth','share_reach')` | Drives KPI weighting |
| `weekly_budget_hours` | `NUMERIC(5,2)` | `NOT NULL CHECK (weekly_budget_hours > 0)` | e.g., `6.00` (`CLM-001`) |
| `preferred_languages` | `TEXT[]` | `NOT NULL DEFAULT '{en,hinglish}'` | `en`, `hi`, `hinglish` (`CLM-005`) |
| `is_demo_workspace` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | Isolates synthetic demo data (`BRIEF-01`) |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | UTC timestamps |

### 3.2 `content_projects` (M1)
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK` | Project identifier |
| `profile_id` | `UUID` | `FK -> creator_profiles(id) ON DELETE CASCADE` | Owner profile |
| `content_group_id` | `UUID` | `NOT NULL` | Leakage-prevention group ID for related edits/cross-posts (`CLM-028`) |
| `slug` | `VARCHAR(100)` | `UNIQUE NOT NULL` | Used in delete confirmation (`02-SRS §2.1`) |
| `title` | `VARCHAR(200)` | `NOT NULL` | Human title |
| `topic_tag` | `VARCHAR(80)` | `NOT NULL` | Used by cohort comparator (`FR-015`) |
| `primary_language` | `VARCHAR(16)` | `NOT NULL CHECK IN ('en','hi','hinglish')` | Spoken language (`CLM-005`) |
| `description` | `TEXT` | `NULLABLE` | Optional creator notes/brief |
| `is_demo` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | Never mixed with personal analytics |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | UTC audit timestamps |

### 3.3 `edit_versions` (M1)
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK` | Edit identifier |
| `project_id` | `UUID` | `FK -> content_projects(id) ON DELETE CASCADE` | Parent project |
| `version_number` | `INTEGER` | `NOT NULL CHECK (version_number >= 1)` | Unique `(project_id, version_number)` |
| `parent_edit_id` | `UUID` | `NULLABLE FK -> edit_versions(id) ON DELETE SET NULL` | Links `v2 -> v1` (`FR-002`) |
| `notes` | `TEXT` | `NULLABLE` | Edit summary or revision notes |
| `original_filename` | `VARCHAR(255)` | `NULLABLE` | Sanitised original filename |
| `media_path` | `TEXT` | `NULLABLE` | Local path to `.mp4`/`.mov` (`CLM-032`) |
| `media_storage_mode` | `VARCHAR(24)` | `NOT NULL DEFAULT 'metadata_only' CHECK IN ('reference_readonly','managed_copy','metadata_only')` | Preserves original file (`FR-004`) |
| `file_sha256` | `CHAR(64)` | `NULLABLE` | Bit-integrity check (`NFR-003`); indexed for duplicate detection |
| `file_size_bytes` | `BIGINT` | `NULLABLE CHECK (file_size_bytes >= 0)` | File size in bytes |
| `media_format` | `VARCHAR(64)` | `NULLABLE` | Container format reported by `ffprobe` |
| `video_codec` / `audio_codec` | `VARCHAR(64)` | `NULLABLE` | Stream codecs from `ffprobe` |
| `duration_ms` | `INTEGER` | `NULLABLE CHECK (duration_ms > 0)` | From `ffprobe` |
| `width_px` / `height_px` | `INTEGER` | `NULLABLE` | e.g., `1080 x 1920` |
| `fps` | `NUMERIC(6,3)` | `NULLABLE` | Frame rate |
| `logged_production_minutes` | `INTEGER` | `NOT NULL DEFAULT 0 CHECK (logged_production_minutes >= 0)` | Maintained transactionally from `time_logs` |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | UTC audit timestamps |

### 3.4 `time_logs` (M1)
- Columns: `id (PK)`, `edit_version_id (FK CASCADE)`, `activity_type CHECK ('research','scriptwriting','recording','editing','thumbnail_cover','publishing','other')`, `duration_minutes INTEGER CHECK (> 0)`, `logged_at TIMESTAMPTZ`, `notes TEXT`, `created_at TIMESTAMPTZ NOT NULL`, `updated_at TIMESTAMPTZ NOT NULL`.

### 3.5 `analysis_jobs` & `technical_observations` (M1)
- **`analysis_jobs`:** `id (PK)`, `edit_version_id (FK CASCADE)`, `job_type CHECK ('technical','transcribe','hook','embed')`, `status CHECK ('queued','running','succeeded','failed_retryable','failed_terminal','cancelled')`, `input_hash CHAR(64)`, `attempt INTEGER DEFAULT 1`, `max_attempts INTEGER DEFAULT 3`, `progress_pct INTEGER NULL (0..100)`, `progress_stage VARCHAR(64)`, `cancel_requested BOOLEAN DEFAULT FALSE`, `pid INTEGER`, `worker_id VARCHAR(128)`, `heartbeat_at TIMESTAMPTZ`, `idempotency_key VARCHAR(128)`, `config_json JSONB`, `detector_versions_json JSONB`, `summary_json JSONB`, `execution_duration_ms INTEGER`, `error_code VARCHAR(64)`, `error_message TEXT`, `started_at`, `finished_at`, `created_at TIMESTAMPTZ NOT NULL`, `updated_at TIMESTAMPTZ NOT NULL`.
  - **Indexes:** `idx_jobs_claimable ON analysis_jobs (status, created_at) WHERE status IN ('queued','failed_retryable')`, `idx_jobs_edit_created`, `idx_jobs_running_heartbeat`, and unique partial index `uq_jobs_idempotency (edit_version_id, job_type, idempotency_key) WHERE idempotency_key IS NOT NULL`.
- **`technical_observations`:** `id (PK)`, `edit_version_id (FK CASCADE)`, `job_id (FK CASCADE)`, `obs_type CHECK ('pause','loudness_integrated','loudness_range','loudness_momentary','loudness_shortterm','loudness_dip','sample_peak','true_peak','true_peak_clipping','black_frame','scene_cut','audio_unavailable')`, `start_ms INTEGER CHECK (>= 0)`, `end_ms INTEGER CHECK (>= start_ms)`, `duration_ms INTEGER CHECK (>= 0)`, `metric_value NUMERIC(10,3)`, `unit VARCHAR(24)`, `threshold_value NUMERIC(10,3)`, `severity CHECK ('info','warning','high')`, `detector_source VARCHAR(32)`, `detector_version VARCHAR(64)`, `observation_key VARCHAR(128)` (`UNIQUE (job_id, observation_key)`), `explanation TEXT`, `suggested_action TEXT`, `details_json JSONB`, `created_at TIMESTAMPTZ NOT NULL`, `updated_at TIMESTAMPTZ NOT NULL`.

### 3.6 `transcripts`, `transcript_segments`, `transcript_revisions`, `speech_analytics`, `hook_analyses`, `hook_suggestions` (M2 Sprint 3)
- **`transcripts`:** `id (PK)`, `edit_version_id (FK CASCADE)`, `job_id (FK SET NULL)`, `is_current` (unique partial index `uq_transcripts_edit_current WHERE is_current = true`), `language_mode CHECK ('auto','en','hi')`, `detected_language`, `asr_engine`, `model_name`, `model_version`, `inference_config_json JSONB`, `current_revision`, `word_count INTEGER`, `needs_human_review BOOLEAN DEFAULT TRUE`, `review_status CHECK ('needs_review','reviewed','outdated')`, `reviewed_at`, `created_at`, `updated_at`.
- **`transcript_segments`:** `id (PK)`, `transcript_id (FK CASCADE)`, `segment_index INTEGER`, `start_ms INTEGER`, `end_ms INTEGER`, `raw_asr_text TEXT NOT NULL`, `edited_text TEXT NOT NULL`, `detected_script CHECK ('latin','devanagari','mixed','unknown')`, `is_human_verified BOOLEAN DEFAULT FALSE`, `revision_number INTEGER DEFAULT 1`, unique `(transcript_id, segment_index)`.
- **`transcript_revisions`:** `id (PK)`, `transcript_id (FK CASCADE)`, `revision_number INTEGER`, `source CHECK ('asr_initial','manual_edit','restore','mark_reviewed')`, `note TEXT`, `word_count INTEGER`, `segments_snapshot_json JSONB NOT NULL`, `created_at`.
- **`speech_analytics`:** `id (PK)`, `edit_version_id (FK CASCADE)`, `transcript_id (FK CASCADE)`, `transcript_revision INTEGER`, `is_outdated BOOLEAN DEFAULT FALSE`, `metrics_json JSONB NOT NULL`, `created_at`, `updated_at`.
- **`hook_analyses`:** `id (PK)`, `edit_version_id (FK CASCADE)`, `transcript_id (FK SET NULL)`, `transcript_revision INTEGER`, `is_outdated BOOLEAN DEFAULT FALSE`, `window_start_ms DEFAULT 0`, `window_end_ms DEFAULT 3000`, `hook_label VARCHAR(40)`, `categories_json JSONB NOT NULL`, `opening_text TEXT`, `initial_silence_ms INTEGER`, `opening_cuts_count INTEGER`, `has_timing_uncertainty BOOLEAN DEFAULT FALSE`, `rationale TEXT NOT NULL`, `created_at`, `updated_at`.
- **`hook_suggestions`:** `id (PK)`, `hook_analysis_id (FK CASCADE)`, `rank_order INTEGER`, `suggested_hook_text TEXT NOT NULL`, `mechanism_reason TEXT NOT NULL`, `evidence_refs JSONB NOT NULL`, `created_at`, `updated_at`.

### 3.7 `publications`, `publication_revisions`, `import_batches` & `metric_snapshots` (M2 Sprint 4)
- **`publications`:** `id (PK)`, `edit_version_id (FK CASCADE)`, `platform CHECK ('instagram_reels','youtube_shorts')`, `account_label VARCHAR(120) NOT NULL DEFAULT 'primary'`, `external_post_id VARCHAR(128)`, `manual_identity_key VARCHAR(128) NOT NULL`, `permalink TEXT`, `published_at TIMESTAMPTZ NOT NULL`, `published_timezone VARCHAR(64) NOT NULL DEFAULT 'UTC'`, `format_type CHECK ('reel','short')`, `source CHECK ('manual','csv_import','api_sync')`, `status CHECK ('active','archived')`, `packaging_minutes INTEGER NOT NULL DEFAULT 0 CHECK (>= 0)`, `metric_regime VARCHAR(48) NOT NULL`, `notes TEXT`, `is_demo BOOLEAN NOT NULL DEFAULT FALSE`, `created_at` / `updated_at TIMESTAMPTZ`.
  - Unique constraints: `UNIQUE (platform, account_label, external_post_id) WHERE external_post_id IS NOT NULL` and `UNIQUE (platform, account_label, manual_identity_key)`.
- **`publication_revisions`:** `id (PK)`, `publication_id (FK CASCADE)`, `revision_number INTEGER NOT NULL`, `change_reason TEXT`, `snapshot_json JSONB NOT NULL`, `created_at TIMESTAMPTZ`.
- **`import_batches`:** `id (PK)`, `status CHECK ('preview','committed','expired','cancelled','failed')`, `source_format CHECK ('manual','canonical_csv','generic_csv','youtube_studio_csv','meta_business_csv','api_sync')`, `filename TEXT`, `file_sha256 CHAR(64)`, `mapping_sha256 CHAR(64)`, `validation_token VARCHAR(64) UNIQUE`, `column_mapping_json JSONB`, `staged_rows_json JSONB`, `preview_summary_json JSONB`, `idempotency_key VARCHAR(128)` (`uq_import_batches_idempotency WHERE idempotency_key IS NOT NULL`), `rows_total`, `rows_inserted`, `rows_superseded`, `rows_skipped_dup`, `rows_rejected`, `expires_at TIMESTAMPTZ`, `committed_at TIMESTAMPTZ`, `created_at` / `updated_at`.
- **`metric_snapshots`:**
  - `id (PK)`, `publication_id (FK CASCADE)`, `import_batch_id (FK SET NULL)`, `revision_number INTEGER NOT NULL DEFAULT 1`, `captured_at TIMESTAMPTZ NOT NULL`, `imported_at TIMESTAMPTZ NOT NULL`, `source CHECK ('manual','csv_import','api_sync')`, `metric_regime VARCHAR(48) NOT NULL`, `post_age_hours NUMERIC(8,2) NOT NULL CHECK (post_age_hours >= 0)`, `age_bucket_hours INTEGER NOT NULL CHECK (age_bucket_hours IN (6,12,24,48,72,168,336,720))`, `units_json JSONB`, `correction_reason TEXT`, `row_payload_hash CHAR(64) NOT NULL`, `is_active BOOLEAN NOT NULL DEFAULT TRUE`, `supersedes_snapshot_id UUID NULLABLE FK -> metric_snapshots(id) ON DELETE SET NULL`, `created_at TIMESTAMPTZ`.
  - **Common Nullable Raw Metrics (all `>= 0` when non-null):** `views BIGINT`, `likes BIGINT`, `comments BIGINT`, `shares BIGINT`, `attributed_followers_gained INTEGER`, `avg_watch_duration_sec NUMERIC(8,3)`.
  - **Platform-Specific Nullable Metrics:** `ig_reach BIGINT`, `ig_saved BIGINT`, `ig_reels_skip_rate NUMERIC(5,4)`, `yt_engaged_views BIGINT`, `yt_stayed_to_watch_pct NUMERIC(6,3)`.
  - **Anti-Duplicate Constraints:**
    - `UNIQUE (publication_id, age_bucket_hours, row_payload_hash)` — identical re-imports are blocked at DB level (`FR-013`).
    - `CREATE UNIQUE INDEX uq_active_snapshot_bucket ON metric_snapshots (publication_id, age_bucket_hours) WHERE is_active = TRUE;` — guarantees **at most one active snapshot per publication per age bucket**, preventing double-counting!

### 3.8 `recommendations`, `experiments`, `experiment_outcomes` (M2)
- **`recommendations`:** `id (PK)`, `edit_version_id (FK CASCADE)`, `comparison_run_id UUID NULLABLE`, `category VARCHAR(48)`, `title TEXT`, `recommended_action TEXT`, `evidence_links JSONB`, `decision_status CHECK ('proposed','accepted','modified','rejected','deferred')`, `decision_notes TEXT`, `decided_at TIMESTAMPTZ`.
- **`experiments`:** `id (PK)`, `recommendation_id (FK CASCADE)`, `baseline_edit_id (FK -> edit_versions)`, `revised_edit_id (FK -> edit_versions NULLABLE)`, `hypothesis_statement TEXT NOT NULL`, `planned_change TEXT NOT NULL`, `actual_changes_made TEXT`, `target_metric VARCHAR(48) NOT NULL`, `target_age_bucket_hours INTEGER NOT NULL DEFAULT 48`, `status CHECK ('planned','edit_recorded','awaiting_snapshot','evaluated','archived')`.
- **`experiment_outcomes`:** `id (PK)`, `experiment_id (FK CASCADE)`, `verdict CHECK ('supported','refuted','inconclusive') NOT NULL`, `baseline_value NUMERIC`, `revised_value NUMERIC`, `absolute_delta NUMERIC`, `uncertainty_note TEXT NOT NULL`, `confounders_detected JSONB NOT NULL DEFAULT '[]'`, `sample_size_baseline INTEGER`, `sample_size_revised INTEGER`, `evaluated_at TIMESTAMPTZ`.

### 3.9 M2 Planner & M3/M4 Tables
- **`weekly_plans` & `planned_tasks` (M2):** `week_start_date DATE UNIQUE`, `budget_hours_snapshot NUMERIC(5,2)`, tasks with `estimated_minutes > 0`, `status`.
- **`audience_comments` & `embeddings` (M3):** `audience_comments` (`label CHECK ('question','objection','praise','request','abstain_low_confidence')`, `confidence`); `embeddings` (`source_type`, `source_id`, `vector(384)` with HNSW index in `pgvector`).
- **`forecast_models` & `forecast_runs` (M4):** `model_version`, `cv_mae_model`, `cv_mae_baseline`, `gate_passed BOOLEAN DEFAULT FALSE`.

---

## 4. Reference Anti-Double-Counting SQL Queries

### 4.1 Weekly Production Effort (Zero Cross-Post Double-Counting)
```sql
SELECT
  cp.id AS project_id,
  ev.id AS edit_version_id,
  ROUND(ev.logged_production_minutes / 60.0, 2) AS edit_production_hours,
  COALESCE(SUM(p.packaging_minutes), 0) / 60.0 AS platform_packaging_hours,
  COUNT(p.id) AS publication_count
FROM content_projects cp
JOIN edit_versions ev ON ev.project_id = cp.id
LEFT JOIN publications p ON p.edit_version_id = ev.id
WHERE cp.is_demo = FALSE
GROUP BY cp.id, ev.id;
```

### 4.2 Active Fixed-Age KPI Calculation (Zero Snapshot Double-Counting & Safe Null/Zero Handling)
```sql
SELECT
  p.id AS publication_id,
  p.platform,
  ms.age_bucket_hours,
  ms.views,
  CASE WHEN ms.views > 0 AND ms.shares IS NOT NULL
       THEN ROUND((ms.likes + ms.comments + ms.shares)::NUMERIC / ms.views, 6)
       ELSE NULL END AS engagement_rate_by_views,
  CASE WHEN ms.views > 0 AND ms.attributed_followers_gained IS NOT NULL
       THEN ROUND(ms.attributed_followers_gained::NUMERIC / ms.views, 6)
       ELSE NULL END AS follower_conversion_rate,
  CASE WHEN ev.duration_ms > 0 AND ms.avg_watch_duration_sec IS NOT NULL
       THEN ROUND((ms.avg_watch_duration_sec / (ev.duration_ms / 1000.0)) * 100.0, 2)
       ELSE NULL END AS avg_percentage_watched,
  CASE WHEN ev.logged_production_minutes > 0 AND ms.attributed_followers_gained IS NOT NULL
       THEN ROUND(ms.attributed_followers_gained::NUMERIC / (ev.logged_production_minutes / 60.0), 2)
       ELSE NULL END AS followers_per_production_hour
FROM publications p
JOIN edit_versions ev ON ev.id = p.edit_version_id
JOIN metric_snapshots ms ON ms.publication_id = p.id AND ms.is_active = TRUE;
```

---

## 5. Migration, Rollback & Retention Strategy

- **Migrations:** All DDL changes managed strictly via numbered **Alembic** revisions (`alembic upgrade head`). Every migration must define both `upgrade()` and `downgrade()` (`alembic downgrade -1`) tested in CI against a clean Postgres container.
- **Pre-Migration Backup:** Local CLI wrapper runs `pg_dump --format=custom` to `data/backups/pre_mig_<timestamp>.dump` before applying destructive migrations.
- **Retention & Cascade Deletion (`FR-020`):** Deleting a `content_projects` row cascades in PostgreSQL across edits, time logs, jobs, observations, transcripts, hooks, publications, snapshots, and experiments; application service layer verifies `derived/{edit_id}` removal in the same transaction lifecycle.
- **Demo Isolation:** `is_demo = TRUE` rows are excluded from all personal KPI, cohort, and planner queries via mandatory query scope filters (`WHERE is_demo = FALSE` unless explicit `?workspace=demo`).
- **Sprint 5 M2 Decision-Loop Extension (`20261219_0005`):** Replaced table-wide `uq_ms_pub_bucket_payload_hash` with partial unique index `uq_ms_active_pub_bucket_payload_hash (WHERE is_active = true)` for clean `A -> B -> A` snapshot restorations, and added `comparison_runs`, `recommendations`, `experiments`, `experiment_outcomes`, `weekly_plans`, and `planned_tasks` (documented in [schema-and-recovery.md](./implementation/sprint-05/schema-and-recovery.md)).
