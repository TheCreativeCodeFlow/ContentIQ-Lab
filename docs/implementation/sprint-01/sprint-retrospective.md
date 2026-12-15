# Sprint 1 — Retrospective

**Document Version:** 1.0.0  
**Date:** 2026-12-15  

## What Went Well
- Pre-sprint verification caught two subtle documentation errors early (Redis 8 `AGPLv3` tri-license and Meta's Facebook-Page-free *Instagram API with Instagram Login* flow), plus API/DB alignment gaps (`7` Sprint 1 time categories, `PATCH /projects/{id}`, `/media/upload`, `/media/stream`).
- Isolated PostgreSQL (`127.0.0.1:5434`) and `static-ffmpeg` inside `.venv` avoided all collisions with existing containers/databases on the machine.
- Automated contract tests (`test_sprint1_routes_match_openapi_doc`) and Playwright E2E + Axe caught real component/routing defects immediately.

## Challenges & Adaptations
- Host port `3000` and `5433` were occupied by unrelated services; explicit port discovery in `TSK-001` enabled clean isolation on `3001`, `8000`, and `5434`.
- Sandbox HTTP proxy settings required explicit `--noproxy '*'` / `NO_PROXY=127.0.0.1,localhost` when verifying local loopback endpoints.

## Readiness for Sprint 2 (`TSK-006` through `TSK-008`)
- Database schema already includes `analysis_jobs` and `technical_observations` with `idx_jobs_claimable` partial index.
- Media streaming (`206 Partial Content`) and metadata verification are already verified end-to-end, allowing Sprint 2 to focus directly on the `SKIP LOCKED` worker, FFmpeg filters (`silencedetect`, `blackdetect`, `ebur128`, `scdet`), and interactive timeline click-to-seek UI (`FR-005`–`FR-007`).
