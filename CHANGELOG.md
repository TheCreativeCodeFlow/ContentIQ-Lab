# Changelog

All notable changes to **ContentIQ Lab** are documented in this file.  
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and Semantic Versioning.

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
