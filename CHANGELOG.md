# Changelog

All notable changes to **ContentIQ Lab** are documented in this file.  
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and Semantic Versioning.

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
