# Database Schema (`0005`) & Snapshot Recovery Architecture

**Migration Revision:** `20261219_0005` (`apps/api/alembic/versions/20261219_0005_sprint5_cohorts_experiments_planner.py`)  
**Parent Revision:** `20261219_0004`  

## 1. Entities Added in Alembic `0005`

- `comparison_runs`: Stores saved cohort definitions, platform, `metric_regime`, `age_bucket_hours`, `tolerance_hours`, `summary_json`, full `included_posts_json`, full `excluded_posts_json`, and `input_snapshot_revisions_json`.
- `recommendations`: Stores deterministic rule output tied to `comparison_run_id` and `edit_version_id`, creator `decision_status` (`proposed`, `accepted`, `modified`, `rejected`, `deferred`), and decision timestamps.
- `experiments`: Stores `recommendation_id` (nullable for cold-start), `baseline_edit_id`, `revised_edit_id`, locked plan JSON (`locked_plan_json`, `plan_version`), `actual_changes_made`, `linked_publication_ids_json`, `suggestion_implemented`, and lifecycle `status`.
- `experiment_outcomes`: Append-only versioned evaluations (`evaluation_version` unique per experiment), `verdict`, `observed_direction`, `evidence_strength`, `confounders_detected_json`, `input_snapshot_revisions_json`, and `is_stale` / `stale_reason` tracking.
- `weekly_plans` & `planned_tasks`: Stores `(profile_id, is_demo, week_start_date, timezone)` unique weekly capacity budgets (`budget_minutes >= 0`) and linked tasks with `carry_over_from_task_id` self-reference.

## 2. `A -> B -> A` Restoration vs Stale Replay Handling (`FR-013`)

- In Sprint 4, `uq_ms_pub_bucket_payload_hash` was a table-wide unique constraint across all revisions (active and superseded). That blocked restoring a previously superseded snapshot `A` after temporary erroneous revision `B`.
- Alembic `0005` replaces `uq_ms_pub_bucket_payload_hash` with partial unique index:
  ```sql
  CREATE UNIQUE INDEX uq_ms_active_pub_bucket_payload_hash
    ON metric_snapshots (publication_id, age_bucket_hours, row_payload_hash)
    WHERE is_active = true;
  ```
- Under `SELECT ... FOR UPDATE` on the parent `Publication` row:
  - Identical match to currently active snapshot -> idempotent skip (`skipped_duplicate`).
  - Re-match to an archived prior snapshot (`is_active = false`) WITH explicit `correction_reason` OR strictly newer `captured_at` -> supersedes `B` cleanly and inserts new active `rev #3` (`superseded_previous`).
  - Unreasoned replay with equal/older `captured_at` -> rejected on manual entry (`409 STALE_SNAPSHOT_REPLAY`) and ignored on CSV import (`skipped_duplicate`).
- Whenever a new active snapshot supersedes a prior snapshot on a publication referenced in any `ExperimentOutcome.input_snapshot_revisions_json`, `publication_service.py` marks those outcomes `is_stale = true` with an explicit `stale_reason`.
