# Observation Schema, Alembic Migration `0002` & ER Diagram

**Models:** [`apps/api/app/db/models.py`](../../../apps/api/app/db/models.py)  
**Migration:** [`apps/api/alembic/versions/20261217_0002_sprint2_technical_analysis.py`](../../../apps/api/alembic/versions/20261217_0002_sprint2_technical_analysis.py)

---

## 1. Schema Extensions (`20261217_0002`)

Additive migration extending M1 tables without altering Sprint 1 data, verified cleanly via `alembic upgrade head -> downgrade -> upgrade`:

- **`analysis_jobs`:**
  - `max_attempts INTEGER NOT NULL DEFAULT 3 CHECK (max_attempts >= 1)`
  - `progress_pct INTEGER NULL CHECK (progress_pct BETWEEN 0 AND 100)`
  - `progress_stage VARCHAR(64) NULL`
  - `cancel_requested BOOLEAN NOT NULL DEFAULT false`
  - `worker_id VARCHAR(128) NULL`
  - `idempotency_key VARCHAR(128) NULL` (unique partial index `uq_jobs_idempotency` on `(edit_version_id, job_type, idempotency_key) WHERE idempotency_key IS NOT NULL`)
  - `config_json JSONB NULL`, `detector_versions_json JSONB NULL`, `summary_json JSONB NULL`
  - `execution_duration_ms INTEGER NULL CHECK (execution_duration_ms >= 0)`
  - Indexes: `idx_jobs_edit_created`, `idx_jobs_running_heartbeat`
- **`technical_observations`:**
  - `duration_ms INTEGER NULL CHECK (duration_ms >= 0)`
  - `threshold_value NUMERIC(10,3) NULL`
  - `detector_version VARCHAR(64) NULL`
  - `observation_key VARCHAR(128) NULL` with `UNIQUE (job_id, observation_key)` preventing duplicate observations across retries
  - `explanation TEXT NULL`, `suggested_action TEXT NULL`
  - Expanded `obs_type` check allowing: `pause`, `loudness_integrated`, `loudness_range`, `loudness_momentary`, `loudness_shortterm`, `loudness_dip`, `sample_peak`, `true_peak`, `true_peak_clipping`, `black_frame`, `scene_cut`, `audio_unavailable`.

## 2. Updated M1 Entity-Relationship Diagram

```mermaid
erDiagram
    creator_profiles ||--o{ content_projects : owns
    content_projects ||--o{ edit_versions : versions
    edit_versions ||--o| edit_versions : parent_edit
    edit_versions ||--o{ time_logs : logs_effort
    edit_versions ||--o{ analysis_jobs : schedules
    analysis_jobs ||--o{ technical_observations : produces
    edit_versions ||--o{ technical_observations : anchors
```
