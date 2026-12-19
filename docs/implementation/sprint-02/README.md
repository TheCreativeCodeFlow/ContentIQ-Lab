# Sprint 2 Documentation Index — Video & Audio Intelligence Engine (`M1 Technical Core`)

**Sprint:** Phase 1 — Sprint 2 (`TSK-006`, `TSK-007`, `TSK-008`)  
**Release Tag:** `v0.2.0`  
**Previous Release:** `v0.1.0` (`dfecb042b84405528942efb5ba2354895772ecd6`)  
**Date:** 2026-12-19

## Implementation Documents
- [implementation-report.md](./implementation-report.md) — Executive summary, delivered architecture, M1 gate outcome
- [worker-architecture.md](./worker-architecture.md) — PostgreSQL `FOR UPDATE SKIP LOCKED` queue, single concurrency, process-group isolation
- [job-lifecycle.md](./job-lifecycle.md) — State machine, heartbeats, cancellation, retries, idempotency
- [ffmpeg-analysis.md](./ffmpeg-analysis.md) — Single-pass `silencedetect`, `blackdetect`, `ebur128`, `scdet` pipelines and formulas
- [detector-configuration.md](./detector-configuration.md) — Default parameters, ranges, and review thresholds
- [observation-schema.md](./observation-schema.md) — Alembic migration `20261217_0002`, provenance columns, units, ER diagram
- [api-implementation.md](./api-implementation.md) — Sprint 2 REST endpoints and OpenAPI parity verification
- [timeline-ui.md](./timeline-ui.md) — Video player upgrades, synchronized timeline, observation cards, 9 UI states
- [synthetic-dataset.md](./synthetic-dataset.md) — 14 reproducible FFmpeg fixtures and expected-vs-actual accuracy results
- [performance-benchmarks.md](./performance-benchmarks.md) — Apple M5 1080p/4K benchmarks, RTF, RSS, worker latencies
- [testing-report.md](./testing-report.md) — Complete Pytest, Ruff, Mypy, Vitest, Build, Playwright & Axe test summary
- [crash-recovery.md](./crash-recovery.md) — Stale worker recovery, SIGKILL mid-FFmpeg verification, DB resilience
- [privacy-review.md](./privacy-review.md) — Loopback isolation, SHA-256 pre/post media integrity, zero external calls
- [known-issues.md](./known-issues.md) — Documented limitations and non-blocking constraints
- [sprint-retrospective.md](./sprint-retrospective.md) — Engineering lessons learned (row-lock self-deadlock & macOS `killpg` zombie handling)
- [m1-release-checklist.md](./m1-release-checklist.md) — M1 release gate verification table

## Recovery Diagnostics (Included in History)
- [recovery-report.md](./recovery-report.md) — Initial workspace and process recovery audit
- [completion-audit.md](./completion-audit.md) — Line-by-line Sprint 2 code audit table
- [test-hang-investigation.md](./test-hang-investigation.md) — Root-cause investigation of the interrupted pytest row-lock stall
- [execution-checkpoint.md](./execution-checkpoint.md) — Recovery execution progression tracker
