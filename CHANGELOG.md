# Changelog

All notable changes to **ContentIQ Lab** are documented in this file.  
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and Semantic Versioning.

---

## [v0.5.0] — 2026-12-19 — Same-Age Cohorts, Experiment Lab, Weekly Planner & Portable Reports (Phase 2, Sprint 5 / M2 MVP Completion)

### Added
- **Sprint 4 Follow-Up Closures (`EVD-001`, `EVD-002`):**
  - Resolved `HK-10` Devanagari word-boundary regex leak (`_DEV_WORD_CLASS` excludes dandas `U+0964–U+0965`), raising 10-case hook precision from `0.7692` to `0.8333` (`recall: 1.0`).
  - Added Alembic revision `20261219_0005` replacing `uq_ms_pub_bucket_payload_hash` with active-only partial index `uq_ms_active_pub_bucket_payload_hash (WHERE is_active = true)` so deliberate `A -> B -> A` restorations succeed (`correction_reason` or newer `captured_at`) while stale unreasoned replays fail (`409 STALE_SNAPSHOT_REPLAY`).
  - Disclosed Instagram Follows vs YouTube Subscribers Gained audience overlap and separated packaging effort in `effort_dedup_summary` & `/analytics`; added expired/abandoned CSV preview cleanup (`csv_import_service.py`).
- **Same-Age Cohort Comparator (`TSK-013`, `FR-015`, `NFR-011`):**
  - Added `cohort_service.py`, `/comparisons/cohort` endpoints, and interactive `/compare` workspace with strict platform/metric-regime/age-bucket isolation, `content_group_id` sibling deduplication, R-7 median/Q1/Q3/IQR + pooled rate separation, full included & excluded audit ledgers, and `insufficient_cohort` warnings (`N < 3`).
- **Rule Recommendations & Experiment Lab (`TSK-014`, `FR-016`, `FR-017`):**
  - Added `experiment_service.py`, `/recommendations/*` & `/experiments/*` routes, and `/experiments` UI supporting rule-based recommendations, creator decision gating (`422` on unaccepted launch), manual cold-start hypotheses, pre-launch plan locking (`409 PLAN_LOCKED`), adherence tracking separate from acceptance, confounder detection (`topic_shift`, `duration_shift`), versioned outcomes, and automatic snapshot staleness invalidation (`is_stale = true`).
- **Weekly 6-Hour Planner & Portable Reports (`TSK-015`, `FR-018`, `FR-019`):**
  - Added `planner_service.py`, `report_service.py`, `/planner`, and `/reports` with 360-minute budget tracking, non-blocking overrun warnings, zero-capacity weeks, shared-edit production deduplication across cross-posted publications, cross-week carry-over, HTML/Markdown XSS escaping, UTF-8 Devanagari preservation, null-preserving JSON (`sprint5-report-v1`), and path stripping (`outbound_network_calls: 0`).
- **Scale Benchmark & M2 MVP Verification (`NFR-006`):**
  - Benchmarked 1,000 deterministic publications (`EVD-004`): `GET /api/v1/analytics/summary` at `82.970 ms` p95 (`8` queries) and `POST /api/v1/comparisons/cohort` at `109.911 ms` p95 (`15` queries) vs `<= 300ms` budget.

### Bug Fixes
- Fixed critical `@axe-core/playwright` `button-name` accessibility violation on `/planner` (`aria-label="Add Planned Task"`) and serious `scrollable-region-focusable` violation on `/reports` preview `<pre>` (`tabIndex={0}`).

### Database Changes
- Added Alembic revision `20261219_0005_sprint5_cohorts_experiments_planner.py` (`comparison_runs`, `recommendations`, `experiments`, `experiment_outcomes`, `weekly_plans`, `planned_tasks`, plus partial unique index `uq_ms_active_pub_bucket_payload_hash`).

### Testing & Evidence
- `47/47` backend `pytest` (`0` `ruff`/`mypy` issues across 70 source files), `13/13` frontend `vitest` (`0` `lint`/`tsc`/`build` errors across 14 routes), `5/5` Playwright E2E journeys (`sprint1`..`sprint5`) with `0` Axe accessibility violations, and `EVD-004` 1,000-publication benchmark pass.

### Known Limitations
- M3 Grounded Assistant (`/assistant`, `pgvector`, Ollama) and M4 OAuth / ML Forecasting remain gated/disabled until Sprint 6+.
- Synthetic validation fixtures (`native_template_verified: false`) remain in use pending creator CSV & DaVinci file onboarding.

---

## [v0.4.0] — 2026-12-19 — Publication Tracking, Dry-Run CSV Importer & Performance Analytics (Phase 2, Sprint 4 / M2 Analytics Slice)

### Added
- **Sprint 3 Evaluation Reconciliation (`EVD-001`):** Documented `EVD-004` vs `EVD-005` `EVAL-EN-SIL-PAD` concatenation difference (`0.0` vs `0.3333` normalized EN WER), recorded forced vs auto Hinglish glossary recall, and identified the Devanagari `HK-10` `\b` word-boundary limitation cleanly without altering Sprint 3 benchmark outputs.
- **Publications & Immutable Snapshots (`TSK-011`, `FR-011`, `FR-013`, `NFR-007`):**
  - Alembic revision `20261219_0004` adding `publications` (with `account_label`, `external_post_id`, auto-generated `manual_identity_key`, `published_timezone`, `format_type`, `status`, `packaging_minutes`, `metric_regime`, `is_demo`), `publication_revisions`, `import_batches`, and `metric_snapshots` (partial unique `uq_active_snapshot_bucket` + `uq_ms_pub_bucket_payload_hash`).
  - Integrated `PublicationsPanel` directly into `/projects/[id]` (`EditVersion` studio) with Create/Edit/Archive controls, manual snapshot entry/correction (`superseded_previous` vs `skipped_duplicate`), and immutable snapshot revision audit table.
- **Dry-Run CSV Validation & Transactional Importer (`FR-012`, `FR-013`):**
  - Downloadable neutral canonical template (`GET /api/v1/imports/csv/template`), interactive column mapping overrides (`CsvImporterCard.tsx`), UTF-8 BOM & quoted CSV parsing, formula-injection blocking (`=`, `+`, `-`, `@`, `\t`), ambiguous slash-date rejection, checksum-bound `STALE_PREVIEW` guard, `Idempotency-Key` commit deduplication, and explicit unverified warnings (`native_template_verified: false`) on `youtube_studio_csv` / `meta_business_csv` presets.
- **KPI Calculator & Interactive `/analytics` Dashboard (`TSK-012`, `FR-014`, `NFR-006`, `NFR-008`, `NFR-011`):**
  - Tested KPI engine (`metrics_calculator.py`) matching `docs/examples/expected-calculations.json` (`7.5%`, `1.2%`, `60.0%`, `0.5%`, `6.0 /hr`, loops `>100%`, missing-component `null` preservation), deduplicating cross-posted `EditVersion` production hours (`2.00h` for `28` combined followers -> `14.00 /hr`), and separating `youtube_shorts` (`Views` vs `Engaged Views`) from `instagram_reels` (`Views` vs `IG Reach`).
  - Interactive `/analytics` page with isolated Personal/Demo workspace switch, Creator Goal banner, Platform & Age Bucket (`6h..720h`) filters, Post Publication Date SVG trend chart, accessible KPI Drill-Down Table (`responsive-table` guidance), and Excluded Publications ledger.
  - Updated `DELETE /api/v1/projects/{id}?dry_run=true` (`FR-020`) to report cascading `publications` and `metric_snapshots` counts.

### Testing & Evidence
- `38/38` backend `pytest` tests (`0` `ruff` / `mypy` issues), `5/5` canonical fixture cases, `8/8` frontend Vitest component tests, `4/4` Playwright E2E journeys (`sprint1`, `sprint2`, `sprint3`, `sprint4`) with `0` Axe accessibility violations, and `1.59 ms` p95 empty/small-DB `/analytics/summary` latency.

### Known Limitations
- Native creator exports for `youtube_studio_csv` and `meta_business_csv` remain unverified against real account exports (`native_template_verified: false`).
- `NFR-006` latency (`1.59 ms` p95) was measured on an empty/small database; 1,000-publication synthetic scale benchmarking and remaining M2 modules (`FR-015`–`FR-019`: cohorts, experiments, weekly planner, reports) remain deferred to Sprint 5.

---

## [v0.3.0] — 2026-12-19 — Local Speech Recognition, Speech Analytics & Opening Hook Diagnostics (Phase 2, Sprint 3 / M2 Speech & Hook Slice)

### Added
- **Local Multilingual Speech Engine (`TSK-009`, `FR-008`):** Reproducible `scripts/install_whisper_cpp.py` compiling `whisper.cpp v1.7.6` natively on Apple Silicon with Metal GPU (`ggml-metal`), plus `scripts/download_whisper_models.py` fetching SHA-1/SHA-256 verified MIT multilingual models (`ggml-tiny.bin`, `ggml-base.bin`, `ggml-small.bin`) into gitignored `data/models/whisper/`.
- **M5 Benchmarks & Audio Pipeline (`NFR-005`, `NFR-012`):** `scripts/benchmark_whisper_models.py` selecting `small` (`1.272s` on `27.91s` speech, `0.0456` RTF, `729.98 MiB` RSS, `3.87 ms` cancel latency); controlled `16 kHz` mono PCM WAV extraction (`audio_extract.py`) with Python PCM16 silence gating (`<= -60 dBFS`), multi-audio handling, `NO_AUDIO_STREAM`/`CORRUPTED_MEDIA` safeguards, pre/post SHA-256 verification, and unconditional `.tmp/{job_id}/` cleanup.
- **Worker & Database Extensions:** Extended PostgreSQL `FOR UPDATE SKIP LOCKED` worker (`apps/api/app/worker/runner.py`) to claim `job_type IN ('technical','transcribe')` sequentially; added Alembic revision `20261219_0003` (`transcripts`, `transcript_segments`, immutable `transcript_revisions`, `speech_analytics`, `hook_analyses`, `hook_suggestions`).
- **Transcript Editor, Speech Analytics & Hook Diagnostics (`FR-009`, `FR-010`, `TSK-010`):**
  - Segment editing (`PATCH /transcript-segments/{id}`) with optimistic locking (`409 REVISION_CONFLICT`), preserved `raw_asr_text`, immutable revision history/restore, staleness invalidation (`is_outdated`), and `TXT`/`SRT`/`WebVTT` subtitle exports.
  - Transparent EN/HI/Hinglish speech analytics (`word_count`, `overall_wpm`, `active_wpm`, `first_speech`, contextual fillers, meaningful repetition preservation, non-overlapping interval-union pauses).
  - Deterministic 3s/5s/10s opening hook diagnostics (`question`, `problem`, `result`, `curiosity`, `challenge`, `educational_introduction`, `personal_introduction`, `story_opening`, `unclassified`), boundary timing-uncertainty warnings, and editable grounded hook templates—zero fabricated viral scores or retention predictions.
  - React components `TranscriptWorkspace.tsx` and `HookDiagnosticsPanel.tsx` synchronized with `<video>` playback, alongside 33 backend `pytest` tests, 5 frontend `vitest` tests, and Playwright + Axe Sprint 1–3 E2E suites.

### Improvements
- Dynamically reports real `whisper_available` status on `GET /api/v1/health`.
- Extended `GET /api/v1/edits/{edit_id}/jobs` with optional `?job_type=` filtering and shared job enqueueing logic cleanly across `technical` and `transcribe` pipelines.

### Bug Fixes
- Omitted `--output-json-full` (`-ojf`) in `whisper-cli` calls and decoded JSON bytes with `errors="replace"` after benchmarking caught broken BPE UTF-8 splits (`0xd9`) on multi-byte Devanagari tokens.
- Added PCM16 RMS/peak gating before running Whisper after benchmarking showed `small` hallucinating `"you"` on 4.0s pure silence.

### Database Changes
- Added Alembic revision `20261219_0003_sprint3_transcripts_and_hooks.py` (`transcripts`, `transcript_segments`, `transcript_revisions`, `speech_analytics`, `hook_analyses`, `hook_suggestions`) with `upgrade()` / `downgrade()` verified against `contentiq_lab_test`.

### Breaking Changes
- Updated `POST /edits/{edit_id}/jobs/transcribe` in `docs/openapi.yaml` to replace the unimplemented stub `hinglish` enum and `large-v3-turbo-q5` tier with verified Whisper engine modes (`auto`, `en`, `hi`) and local models (`small`, `base`, `tiny`).

### Known Limitations
- Word-level timestamps are omitted (`-oj` segment-only) to avoid partial Devanagari UTF-8 splits; openings crossing `3.00s` flag `has_timing_uncertainty = true`.
- Synthetic TTS accuracy (`EVD-005`) does not reflect noisy real-world Hinglish creator audio; inline review (`needs_human_review = true`) remains required.
- Remaining M2–M4 modules (`CSV imports`, `Publications`, `Cohorts`, `Experiments`, `Planner`, `Ollama/RAG`, `OAuth`, `Forecasting`) remain deferred to Sprint 4+.

---

## [v0.2.0] — 2026-12-19 — Video & Audio Intelligence Engine (Phase 1, Sprint 2 / Complete M1)

### Added
- **PostgreSQL Background Worker (`TSK-006`):** Single-concurrency `FOR UPDATE SKIP LOCKED` worker (`apps/api/app/worker/runner.py`, `python -m app.worker`) integrated into `./scripts/start_dev.sh` and `./scripts/stop_dev.sh`, featuring advisory claim locking, heartbeats, stale job recovery, crash-safe observation purging, `max_attempts=3` retry caps, process-group subprocess cleanup (`SIGTERM` -> `SIGKILL`), and graceful shutdown.
- **Modular FFmpeg Analysers (`FR-005`):** Single-pass audio (`asplit=2`: `silencedetect`, `ebur128=peak=sample+true`) and single-pass video (`split=2`: `blackdetect`, `scdet`) preserving `LUFS`, `LU`, `dBFS`, `dBTP`, EOF pause clamping, audio-less streams, digital silence floors, portrait/rotated/VFR/multi-audio handling, `-protocol_whitelist file,pipe` isolation, and pre/post SHA-256 integrity verification.
- **Sprint 2 REST APIs (`FR-005`, `FR-007`):** `POST /edits/{edit_id}/jobs/technical` (with `Idempotency-Key` & active-job deduplication), `GET /edits/{edit_id}/jobs`, `GET /jobs/{job_id}`, `GET /jobs/{job_id}/progress`, `POST /jobs/{job_id}/cancel`, `POST /jobs/{job_id}/retry`, paginated/filtered `GET /edits/{edit_id}/observations`, and `GET /edits/{edit_id}/analysis-summary`, synchronized in `docs/openapi.yaml`.
- **Interactive Video Analysis UI (`TSK-007`):** Upgraded `MediaWorkspace.tsx` (playback speed, volume/mute, total duration, keyboard shortcuts `Space`/`J`/`K`/`L`, unsupported codec banner), `InteractiveTimeline.tsx` (symbol+color markers, hover/focus tooltips, arrow-key navigation, playhead sync), and `TechnicalAnalysisPanel.tsx` (9 UI states, genuine polling progress, clickable jump-to-timestamp observation cards, factual measurements grid).
- **Synthetic Accuracy, Benchmarks & E2E (`TSK-008`):** 14-category synthetic fixture verifier (`scripts/generate_and_verify_fixtures.py` -> `14/14` pass), Apple M5 benchmark suite (`scripts/benchmark_analysis.py` -> `0.891s` mean on 60s 1080p vs `15.0s` `NFR-004` target), `SIGKILL` subprocess crash recovery test, and 16-step Playwright + Axe Sprint 2 E2E journey with 5 sanitized screenshots.

### Improvements
- Released row/advisory locks deterministically across all early-return polling paths in `recover_stale_jobs()` and `claim_next_job()`.
- Cleared ingested local file path input state automatically upon successful video registration for clean UI privacy hygiene.
- Prioritized `z-index` layering on point markers (`scene_cut`) above overlapping interval bars (`pause`/`black_frame`).

### Bug Fixes
- Fixed PostgreSQL `FOR UPDATE` self-deadlock during worker claim/recovery polling uncovered under interrupted execution recovery (`3f5197f`).
- Fixed `Decimal` JSONB serialization error on `fps` (`probe.py`) and `VARCHAR(64)` banner truncation in `detector_version` (`pipeline.py`).
- Fixed macOS `os.killpg` `PermissionError` when terminating zombie child session groups on live cancellation (`runner.py`).

### Database Changes
- Applied additive Alembic revision `20261217_0002_sprint2_technical_analysis.py` extending `analysis_jobs` (`max_attempts`, `progress_pct`, `progress_stage`, `cancel_requested`, `worker_id`, `idempotency_key`, `config_json`, `detector_versions_json`, `summary_json`, `execution_duration_ms`, partial indexes `uq_jobs_idempotency` and `idx_jobs_running_heartbeat`) and `technical_observations` (`duration_ms`, `threshold_value`, `detector_version`, `observation_key`, `explanation`, `suggested_action`, unique `uq_tech_obs_job_key`, expanded `obs_type` check).

### Breaking Changes
- None (additive M1 schema and REST contracts).

### Known Limitations
- Browser `<video>` inline playback support depends on host Chromium codecs; FFmpeg backend QC still runs cleanly when preview codecs fail.
- Short `<3s` audio clips return `null` (`unavailable`) for EBU R128 sliding-window metrics per specification.
- M2–M4 capabilities (Whisper ASR, Hook suggestions, CSV analytics, Cohorts, Experiments, Ollama, Forecasting, OAuth) remain disabled until Sprint 3+.

---

## [v0.1.0] — 2026-12-15 — Application Foundation (Phase 1, Sprint 1)

### Added
- **Documentation & Governance Package (`docs/`):** PRD, SRS, Requirements (`FR-001`–`FR-024`, `NFR-001`–`NFR-012`), Module Architecture, User Journeys, System Architecture, Database Schema, OpenAPI 3.1 contract (`docs/openapi.yaml`), UX Wireframes, AI/ML Design, Data & Evaluation Matrix, Roadmap & Testing, ADRs/Risk Register, Evidence Registry (`sources.csv`, `claims.csv`, `research-review.md`), Synthetic Examples, Validation Utility (`docs/scripts/validate_docs.py`), and Sprint 1 Implementation Reports (`docs/implementation/sprint-01/`).
- **Version Control & Synchronisation Governance:** Root `AGENTS.md`, `CHANGELOG.md`, and `docs/version-control/` (`git-workflow.md`, `branch-strategy.md`, `release-history.md`, `recovery-guide.md`).
- **Backend (`apps/api/`):** FastAPI application bound strictly to `127.0.0.1:8000` with Host/Origin loopback guard (`ADR-002`), sanitised structured JSON logging, `/health`, `/overview`, `/profile`, `/projects` CRUD + dry-run/confirmed cascade deletion, `/edits` versioning, 7-category `/time-logs` CRUD (`research`, `scriptwriting`, `recording`, `editing`, `thumbnail_cover`, `publishing`, `other`), non-destructive `.mp4`/`.mov` ingestion (local path `reference_readonly`/`managed_copy` & multipart upload), `ffprobe` validation, SHA-256 duplicate detection, and HTTP `206` byte-range streaming.
- **Frontend (`apps/web/`):** Dark-theme responsive Next.js 15 UI on `127.0.0.1:3001` covering Overview (genuine DB metrics & empty onboarding state), Content Library, Content Project Details (with native `<dialog>` delete confirmation), Video Import & Preview (metadata + `<video>` seek controls), Production Time Tracker, Creator Profile, and Settings.
- **Tooling & Tests:** Isolated local PostgreSQL 16 startup scripts (`127.0.0.1:5434`), `./scripts/start_dev.sh` / `./scripts/stop_dev.sh`, `pytest` (12 tests covering migrations, API contracts, media integrity `TST-PRIV-001`, privacy/origin `TST-PRIV-004`), `vitest` (2 tests), and Playwright + `@axe-core/playwright` 13-step E2E accessibility suite with 7 captured screenshots.

### Improvements
- Reconciled documentation for Redis 7.4 vs Redis 8 (`AGPLv3` tri-license), Instagram API with Instagram Login vs Facebook Login prerequisites, provisional `>= 30` project forecasting gate wording, and API/database schema parity.
- Forwarded HTML attributes cleanly in `Badge` UI component and hardened Playwright navigation/proxy handling for local `127.0.0.1` execution.

### Bug Fixes
- Fixed `Badge` dropping `data-testid` props caught during E2E testing.
- Configured `--noproxy '*'` / `NO_PROXY=127.0.0.1,localhost` and non-colliding ports (`3001`, `8000`, `5434`) to avoid host port `3000`/`5433` and proxy interference.

### Database Changes
- Applied initial Alembic revision `20261215_0001_m1_foundation.py` creating `creator_profiles`, `content_projects`, `edit_versions`, `time_logs`, `analysis_jobs`, and `technical_observations` with PKs, cascading FKs, CHECK constraints, indexes, and UTC timestamps.

### Breaking Changes
- None (initial `v0.1.0` release).

### Known Limitations
- Foundation release only (not production-ready); background FFmpeg technical analysis worker (`TSK-006`) and M2–M4 capabilities (Whisper ASR, Hook suggestions, CSV/Analytics, Cohort comparison, Experiments, Ollama, Forecasting) are deferred to subsequent sprints.
- Inline browser `<video>` preview depends on host Chromium codec support (H.264/AAC `.mp4` verified end-to-end; ProRes `.mov` ingestion/metadata extraction supported on backend).
