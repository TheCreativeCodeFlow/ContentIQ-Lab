# M1 Milestone Release Checklist (`v0.2.0`)

**Milestone:** M1 — Foundation & Video/Audio Technical Core  
**Target Tag:** `v0.2.0`  
**Verification Date:** 2026-12-19

| Gate Criterion | Requirement / Task | Verification Evidence | Status |
|---|---|---|---|
| Application & worker start/stop cleanly | `TSK-006`, `ADR-002` | `scripts/start_dev.sh` / `stop_dev.sh`, HTTP 200 `/health` & `/` | **PASS** |
| Alembic `0002` upgrade/downgrade cycle | `TSK-006` | `tests/test_migrations.py` (`EVD-002`) | **PASS** |
| Creator profile & project CRUD persist | `FR-001`, `FR-002` | `tests/test_api_contracts.py`, `sprint1_journey.spec.ts` | **PASS** |
| Production effort tracking (zero double-count) | `FR-003` | `tests/test_api_contracts.py`, `sprint1_journey.spec.ts` | **PASS** |
| Video ingestion, metadata, SHA-256 lock, byte-range stream | `FR-004`, `NFR-003` | `test_media_ingestion_and_integrity.py`, `EVD-004`, `EVD-006` | **PASS** |
| FFmpeg technical detectors (`silencedetect`, `blackdetect`, `ebur128`, `scdet`) & 14 fixtures | `FR-005`, `TST-INT-003` | `EVD-004-synthetic-accuracy.json` (`14/14` PASS) | **PASS** |
| Interactive timeline, click-to-seek, 9 UI states | `FR-006`, `TST-E2E-001` | `EVD-003`, `EVD-006` (`<video>.currentTime` seek verified) | **PASS** |
| Worker `SKIP LOCKED`, cancellation `<3s`, retry limits, crash recovery | `FR-007`, `NFR-007`, `TST-INT-004` | `test_worker_and_analysis.py` (`8` tests incl. `SIGKILL` recovery), `EVD-005` (`210ms` cancel) | **PASS** |
| `NFR-004` 60s 1080p performance budget (`<=15s`) | `NFR-004`, `TST-PERF-001` | `EVD-005-performance-benchmarks.json` (`0.891s` mean on Apple M5) | **PASS** |
| Derived-cache cleanup & project cascade delete | `FR-020`, `NFR-010` | `test_corrupted_media_and_project_delete_during_active_processing`, `EVD-006` | **PASS** |
| Loopback-only guard, sanitised evidence, 0 Axe violations | `NFR-001`, `NFR-002`, `NFR-008` | `test_privacy_and_security.py`, `EVD-006` (`0` Axe violations), screenshot review | **PASS** |
| OpenAPI contract parity & documentation validation | `NFR-009`, `TSK-008` | `test_sprint1_routes_match_openapi_doc`, `docs/scripts/validate_docs.py` | **PASS** |
