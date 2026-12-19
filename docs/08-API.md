# ContentIQ Lab — REST API Specification

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Status:** Draft for Review (Pre-Implementation)  
**Purpose:** Specify versioned HTTP REST contracts (`/api/v1/*`), schemas, units, nullable semantics, error formats, pagination, duplicate/idempotency handling, and local access controls for ContentIQ Lab.  
**Dependencies:** [openapi.yaml](./openapi.yaml), [02-SRS.md](./02-SRS.md), [07-Database.md](./07-Database.md), [11-Data-and-Evaluation.md](./11-Data-and-Evaluation.md)  

---

## 1. API Design Conventions & Local Access Controls

- **Base URL:** `http://127.0.0.1:8000/api/v1` (bound strictly to loopback in M1–M3 `NFR-002`; Next.js local UI binds to `http://127.0.0.1:3001` when host port `3000` is occupied).
- **Machine-Readable Contract:** [openapi.yaml](./openapi.yaml) (`OpenAPI 3.1.0`).
- **Origin / Host Guard (`NFR-002`):** Mutating methods (`POST`, `PUT`, `PATCH`, `DELETE`) verify `Origin` / `Referer` matches configured loopback origins (`http://127.0.0.1:3000`, `http://localhost:3000`, `http://127.0.0.1:3001`, `http://localhost:3001` when present from browser) and reject non-loopback `Host` headers (`403 ORIGIN_FORBIDDEN`).
- **Units & Naming:**
  - Time intervals: `_ms` (integer milliseconds), `_sec` (float seconds), `_minutes` (integer minutes), `_hours` (float hours).
  - Ratios vs Percentages: `*_rate` is a `[0, 1]` proportion (e.g., `0.075` for 7.5%), whereas `*_pct` is `[0, 100+]` percentage points (e.g., `60.0`, or `112.5` for looped Shorts `CLM-017`).
  - Nullable Metrics: Unavailable or zero-denominator derived values MUST serialize as JSON `null` alongside a status/reason field (`denominator_zero`, `missing_component`), never `0` or `"NaN"` (`BR-05`).
- **Pagination:** List endpoints accept `?limit=20&offset=0` (`max limit=100`) and return `{ items, total, limit, offset }`.
- **Workspace Isolation:** All analytics, library, and planner endpoints default to `workspace=personal` (`is_demo = false`); `?workspace=demo` queries isolated synthetic demo records (`BRIEF-01`).

---

## 2. Standard Error Envelope

All `4xx`/`5xx` responses return `application/json` conforming to `ErrorResponse`:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "CSV validation failed for 2 rows.",
    "request_id": "req_01J...",
    "details": [
      { "row": 3, "field": "views", "reason": "must be >= 0 (got -120)" },
      { "row": 4, "field": "platform", "reason": "expected instagram_reels or youtube_shorts" }
    ]
  }
}
```

Key HTTP status codes: `400` malformed request, `403` loopback origin violation, `404` resource not found, `409` duplicate resource / active snapshot conflict without update flag, `422` schema/validation error, `503` missing local dependency (`ffmpeg`/`whisper.cpp` unavailable).

---

## 3. Endpoint Groups & Behavioral Contracts

### 3.1 Health & Profile (M1)
- `GET /health`: Reports PostgreSQL connectivity, `ffmpeg` version, `whisper.cpp` availability, Ollama availability (M3), free disk space, and active feature flags (`live_api_sync: false`, `forecasting: false`).
- `GET /profile` & `PUT /profile`: Read/update creator goal, `weekly_budget_hours`, and preferred languages (`FR-001`).

### 3.2 Projects, Edits, Time Logs & Media Ingestion (M1)
- `GET /projects`, `POST /projects`, `GET /projects/{project_id}`, `PATCH /projects/{project_id}`, `DELETE /projects/{project_id}`:
  - `DELETE /projects/{project_id}?dry_run=true` returns impact counts (`edits`, `observations`, `publications`, `snapshots`, `derived_bytes`); actual deletion requires header `X-Confirm-Delete: DELETE <slug>` (`FR-020`).
- `GET /projects/{project_id}/edits`, `POST /projects/{project_id}/edits`, `GET /edits/{edit_id}`: Lists, creates, or fetches `EditVersion` (`v1`, `v2`, optionally referencing `parent_edit_id`).
- `GET /edits/{edit_id}/time-logs`, `POST /edits/{edit_id}/time-logs`, `PATCH /time-logs/{time_log_id}`, `DELETE /time-logs/{time_log_id}`: Lists, logs, updates, or deletes production minutes by activity (`research`, `scriptwriting`, `recording`, `editing`, `thumbnail_cover`, `publishing`, `other`) (`FR-003`).
- `POST /edits/{edit_id}/media` & `POST /edits/{edit_id}/media/upload`: Registers a local `.mp4`/`.mov` path (`reference_readonly` or `managed_copy`) or uploads an untrusted file into managed storage, checks extension/size/`ffprobe` container format, computes `file_sha256`, detects duplicate media hashes, extracts metadata (`duration_ms`, `width_px`, `height_px`, `fps`, `media_format`, `video_codec`, `audio_codec`), and never modifies the creator's original file (`FR-004`).
- `GET /edits/{edit_id}/media/stream`: HTTP `206 Partial Content` byte-range stream for instant `<video>` timeline seeking (`FR-006`).

### 3.3 Technical Analysis, Jobs, Transcripts & Hooks (M1–M2)
- `POST /edits/{edit_id}/jobs/technical` (M1): Enqueues local FFmpeg single-pass audio+video technical analysis job; accepts optional `Idempotency-Key` & `config`, deduplicates concurrent active jobs.
- `GET /edits/{edit_id}/jobs`, `GET /jobs/{job_id}`, `GET /jobs/{job_id}/progress`, `POST /jobs/{job_id}/cancel`, `POST /jobs/{job_id}/retry` (M1): Poll job history/status/genuine progress, cancel cleanly (`<3s`), or retry failed/cancelled jobs (`FR-007`).
- `GET /edits/{edit_id}/observations` & `GET /edits/{edit_id}/analysis-summary` (M1): Return paginated/filtered timestamped technical observations (`start_ms`, `end_ms`, `obs_type`, `metric_value`, `unit`, `severity`, `explanation`, `suggested_action`) and verified summary measurements from the latest `succeeded` job only.
- `POST /edits/{edit_id}/jobs/transcribe` (M2 Sprint 3): Queues local `whisper.cpp` pass (`language_mode`: `auto` | `en` | `hi`, `model_name`: `small` | `base` | `tiny`, optional `domain_prompt` for Hinglish terms); omits native `hinglish` mode honestly as unsupported by Whisper.
- `GET /edits/{edit_id}/transcript`, `GET /edits/{edit_id}/transcript/segments?q=...`, `PATCH /transcript-segments/{segment_id}`, `GET /edits/{edit_id}/transcript/revisions`, `POST .../revisions/{revision_number}/restore`, `POST .../review`, `GET .../export?format=txt|srt|vtt` (M2 Sprint 3): Manages immutable `raw_asr_text`, human `edited_text`, optimistic-lock `REVISION_CONFLICT`, downstream staleness tracking, and subtitle export (`FR-009`).
- `GET/POST /edits/{edit_id}/speech-analytics` (M2 Sprint 3): Computes reproducible multilingual WPM, Active WPM, contextual EN/HI/Hinglish fillers, repetitions, and non-overlapping pauses.
- `POST /edits/{edit_id}/hooks/analyze` & `GET /edits/{edit_id}/hooks` (M2 Sprint 3): Evaluates 3s/5s/10s opening windows deterministically with boundary timing uncertainty flags and evidence-backed editable hook templates (`FR-010`).

### 3.4 Publications, CSV Import & Deterministic Metrics (M2 Sprint 4)
- `GET /publications`, `POST /publications`, `GET /publications/{publication_id}`, `PATCH /publications/{publication_id}`: Manage publications linked to `edit_version_id` with distinct `account_label`, `external_post_id` or `manual_identity_key`, timezone, packaging minutes, archive status, and immutable `PublicationRevision` trail (`FR-011`).
- `POST /publications/{publication_id}/snapshots`: Manual snapshot entry and corrections (`captured_at`, `post_age_hours`, `age_bucket_hours`, nullable metrics). Identical payload skips with `dedup_action: "skipped_duplicate"`; changed payload atomically sets prior active revision `is_active = false` and inserts `dedup_action: "superseded_previous"` (`FR-013`).
- `GET /imports/csv/template`, `POST /imports/csv/validate`, `POST /imports/csv/commit`, `DELETE /imports/csv/preview/{validation_token}`, `GET /imports`: Download neutral template, run checksum-bound dry-run preview (BOM, formula guard, slash-date rejection, `native_template_verified` flag for YT/Meta presets), commit atomically via `validation_token` + `Idempotency-Key`, discard preview, and inspect import batch history (`FR-012`).
- `GET /analytics/summary`: Returns goal banner, cross-post deduplicated production effort (`unique_production_hours`), platform-separated KPIs (`engagement_rate_by_views_pct`, `follower_conversion_rate_pct`, `avg_percentage_watched`, `share_rate_pct`, `followers_per_production_hour`), explicit null reasons, trend points grouped by post publication date, and excluded publications ledger (`FR-014`).

### 3.5 Same-Age Cohort Comparison, Experiments, Planner & Reports (M2 Sprint 5)
- `POST /comparisons/cohort`, `GET /comparisons/cohort`, `GET /comparisons/cohort/{comparison_id}`: Runs/retrieves focal-post or two-group same-age comparisons strictly within platform, metric regime, and tolerance windows; returns R-7 quantiles + pooled rates and full `included_posts` / `excluded_posts` ledgers (`FR-015`).
- `POST /recommendations/generate`, `GET /recommendations`, `POST /recommendations/{recommendation_id}/decision`: Generates rule-based recommendations from saved cohort runs and records creator `accepted`, `modified`, `rejected`, or `deferred` decisions with notes (`FR-016`).
- `POST /experiments`, `GET /experiments`, `GET/PATCH /experiments/{experiment_id}`, `POST /experiments/{experiment_id}/launch`, `POST /experiments/{experiment_id}/cancel`, `POST /experiments/{experiment_id}/evaluate`: Supports rec-backed and manual cold-start experiments, pre-launch `locked_plan_json` (`409 PLAN_LOCKED`), adherence tracking separate from acceptance, versioned outcomes (`supported`, `refuted`, `inconclusive`), confounder flagging, and snapshot staleness invalidation (`FR-017`).
- `GET/POST /planner/tasks`, `PUT /planner/plan`, `PATCH/DELETE /planner/tasks/{task_id}`, `POST /planner/tasks/{task_id}/carry-over`: Manages weekly capacity (`360m` default, supports `0` capacity), non-blocking overrun warnings, shared-edit production deduplication, and cross-week carry-over (`FR-018`).
- `GET /reports/projects/{project_id}?format=markdown|json` & `GET /reports/weekly?week_start_date=...&format=markdown|json`: Exports HTML/Markdown-escaped, null-preserving offline reports with internal paths stripped by default and `outbound_network_calls: 0` (`FR-019`).

---

## 4. Machine-Readable Validation Status

- **Contract File:** [openapi.yaml](./openapi.yaml)
- **Checks Executed:** Verified valid YAML syntax, OpenAPI 3.1 structure via `docs/scripts/validate_docs.py`, and runtime FastAPI route-to-OpenAPI parity across all Sprint 1–5 endpoints via `tests/test_api_contracts.py`.
