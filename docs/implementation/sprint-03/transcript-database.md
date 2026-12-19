# Transcript, Revision, Speech Analytics & Hook Schema (`TSK-009`, `TSK-010`)

**Models:** [`apps/api/app/db/models.py`](../../../apps/api/app/db/models.py)  
**Migration:** [`20261219_0003_sprint3_transcripts_and_hooks.py`](../../../apps/api/alembic/versions/20261219_0003_sprint3_transcripts_and_hooks.py)

---

## 1. Implemented Sprint 3 Tables

- **`transcripts`**: Active/historical ASR runs (`edit_version_id`, `job_id`, `is_current` partial unique index `uq_transcripts_edit_current`, `language_mode`, `detected_language`, `asr_engine`, `model_name`, `model_version`, `inference_config_json`, `current_revision`, `word_count`, `needs_human_review`, `review_status`, `reviewed_at`).
- **`transcript_segments`**: Immutable `raw_asr_text` preserved separately from `edited_text`, `start_ms`, `end_ms` (`end_ms >= start_ms`), `detected_script CHECK ('latin','devanagari','mixed','unknown')`, `is_human_verified`, `revision_number`, unique `(transcript_id, segment_index)`.
- **`transcript_revisions`**: Immutable JSONB segment snapshots per revision (`asr_initial`, `manual_edit`, `restore`, `mark_reviewed`) supporting full auditability and non-destructive revision restore.
- **`speech_analytics`**: Stores `transcript_id`, `transcript_revision`, `is_outdated`, and transparent `metrics_json`.
- **`hook_analyses` & `hook_suggestions`**: Stores `window_start_ms`, `window_end_ms`, `hook_label`, `categories_json` (3s/5s/10s windows + technical inputs), `opening_text`, `initial_silence_ms`, `opening_cuts_count`, `has_timing_uncertainty`, `is_outdated`, `rationale`, and ranked evidence-backed suggestions (`evidence_refs` JSONB).

## 2. Staleness & Cascade Deletion

- Any manual segment edit (`PATCH /transcript-segments/{id}`), revision restore, or re-transcription sets `is_outdated = true` on dependent `speech_analytics` and `hook_analyses` rows until recomputed.
- Deleting a `content_projects` row cascades cleanly (`ON DELETE CASCADE`) across every Sprint 3 table.
