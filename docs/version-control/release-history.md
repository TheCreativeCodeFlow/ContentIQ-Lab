# Release History & Semantic Versioning Plan

**Policy Authority:** [AGENTS.md](../../AGENTS.md)  
**Changelog:** [CHANGELOG.md](../../CHANGELOG.md)  

## Completed & Tagged Releases

| Version | Date | Milestone / Sprint | Summary | Git Tag Status |
|---|---|---|---|---|
| **`v0.5.0`** | 2026-12-19 | Phase 2 — Sprint 5 (`TSK-013`..`TSK-015`, M2 MVP Complete) | Sprint 4 follow-up closures (`HK-10`, `A->B->A` partial unique `0005`, IG/YT gain overlap, preview purge), Same-Age Cohort Comparator (`/compare`), Rule Recommendations & Locked Experiment Lab (`/experiments`), Weekly 6h Planner (`/planner`) & Portable Reports (`/reports`), 1,000-publication benchmark (`82.97ms`/`109.91ms` p95), `47` `pytest` + `13` `vitest` + `5` Playwright/Axe E2E journeys (`0` violations). | Annotated tag `v0.5.0` |
| **`v0.4.0`** | 2026-12-19 | Phase 2 — Sprint 4 (`TSK-011`..`TSK-012`, M2 Analytics Slice) | Sprint 3 evaluation reconciliation (`EVD-001`), Alembic `0004` (`publications`, `publication_revisions`, `import_batches`, `metric_snapshots`), atomic snapshot superseding & duplicate prevention, checksum-bound dry-run CSV importer + canonical template, single tested KPI engine (`7.5%`, `1.2%`, `60%`, `0.5%`, `6.0 /hr`, loops `>100%`, cross-post effort dedup), `/analytics` dashboard + `PublicationsPanel`, `38` `pytest` + `8` `vitest` + `4` Playwright/Axe E2E journeys (`0` violations). | Annotated tag `v0.4.0` |
| **`v0.3.0`** | 2026-12-19 | Phase 2 — Sprint 3 (`TSK-009`..`TSK-010`, M2 Speech & Hooks) | Offline `whisper.cpp v1.7.6` (Metal GPU, MIT `tiny`/`base`/`small` models), `16 kHz` WAV extraction + silence gating, Alembic `0003` (`transcripts`, `transcript_revisions`, `speech_analytics`, `hook_analyses`), optimistic-lock EN/HI/Hinglish editor + TXT/SRT/VTT exports, reproducible speech analytics, 3s/5s/10s opening hook rules, 33 `pytest` + 5 `vitest` + 3 Playwright/Axe E2E journeys. | Annotated tag `v0.3.0` |
| **`v0.2.0`** | 2026-12-19 | Phase 1 — Sprint 2 (`TSK-006`..`TSK-008`, M1 Complete) | PostgreSQL `FOR UPDATE SKIP LOCKED` worker, single-pass FFmpeg analysers (`silencedetect`, `blackdetect`, `ebur128`, `scdet`), Sprint 2 REST APIs + OpenAPI parity, interactive timeline & player UI, `14/14` synthetic accuracy suite, Apple M5 benchmarks (`0.891s` on 60s 1080p), `SIGKILL` crash recovery, and Playwright + Axe E2E suite. | Annotated tag `v0.2.0` |
| **`v0.1.0`** | 2026-12-15 | Phase 1 — Sprint 1 (`TSK-001`..`TSK-005`) | Application foundation: docs package, PostgreSQL M1 schema + Alembic, FastAPI loopback API, `.mp4`/`.mov` non-destructive ingestion + byte-range streaming, 7-category time tracker, 7-page dark Next.js UI, automated test suites + Playwright/Axe evidence. | Annotated tag `v0.1.0` |

## Planned Semantic Version Roadmap (Provisional)

| Target Version | Milestone Scope | Prerequisite Gate |
|---|---|---|
| `v0.3.0` | Local speech transcription (`EN`/`HI`/`Hinglish` Whisper + human editor) | M2 ASR Gate (`TST-ML-001`, `NFR-005` measured) |
| `v0.4.0` | Script & hook intelligence (opening 3s diagnosis + grounded alternatives) | `TST-ML-002` + `TST-INT-005` |
| `v0.5.0` | Analytics dashboard, CSV import, cohort comparator, experiments & weekly planner | Full M2 5-Capability MVP Gate |
