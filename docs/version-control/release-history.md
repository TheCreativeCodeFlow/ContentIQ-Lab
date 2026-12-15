# Release History & Semantic Versioning Plan

**Policy Authority:** [AGENTS.md](../../AGENTS.md)  
**Changelog:** [CHANGELOG.md](../../CHANGELOG.md)  

## Completed & Tagged Releases

| Version | Date | Milestone / Sprint | Summary | Git Tag Status |
|---|---|---|---|---|
| **`v0.1.0`** | 2026-12-15 | Phase 1 — Sprint 1 (`TSK-001`..`TSK-005`) | Application foundation: docs package, PostgreSQL M1 schema + Alembic, FastAPI loopback API, `.mp4`/`.mov` non-destructive ingestion + byte-range streaming, 7-category time tracker, 7-page dark Next.js UI, automated test suites + Playwright/Axe evidence. | Annotated tag `v0.1.0` |

## Planned Semantic Version Roadmap (Provisional)

| Target Version | Milestone Scope | Prerequisite Gate |
|---|---|---|
| `v0.2.0` | Video & audio technical analysis (`TSK-006`..`TSK-008`: FFmpeg `silencedetect`, `blackdetect`, `ebur128`, `scdet` + interactive timeline seek) | M1 Gate (`TST-INT-003`, `TST-E2E-001`, `NFR-004` measured) |
| `v0.3.0` | Local speech transcription (`EN`/`HI`/`Hinglish` Whisper + human editor) | M2 ASR Gate (`TST-ML-001`, `NFR-005` measured) |
| `v0.4.0` | Script & hook intelligence (opening 3s diagnosis + grounded alternatives) | `TST-ML-002` + `TST-INT-005` |
| `v0.5.0` | Analytics dashboard, CSV import, cohort comparator, experiments & weekly planner | Full M2 5-Capability MVP Gate |
