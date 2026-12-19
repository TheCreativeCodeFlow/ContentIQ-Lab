# Sprint 5 Execution Checkpoint Ledger (`v0.4.0` -> `v0.5.0`)

**Branch:** `feature/tsk-013-cohorts-and-followups`  
**Base Commit (`develop`):** `9da776d9f7d6e9122cb95f9f991f9ede733f0a50` (`v0.4.0` at `44ba2803b824b977a801d6bce74653d31aaf92b9`)  

| Step | Task ID | Status | Last Verified Output / Commit |
|---|---|---|---|
| **1** | Baseline Audit & Scope Map | **DONE** | `3c19862` — Baseline `38/38` `pytest`; audited S4 follow-ups & missing `TSK-011/012` register rows |
| **2** | Sprint 4 Follow-Ups (`HK-10`, `A->B->A`, Gain Overlap, Preview Purge) + Alembic `0005` | **DONE** | `41/41` `pytest` + `8/8` `vitest` + `EVD-001`/`EVD-002` + Alembic `0005` cycle (`upgrade/downgrade/upgrade`) |
| **3** | `TSK-013` Same-Age Cohort Comparator (`/compare`) | **DONE** | `629c159` — `5/5 pytest` (`test_sprint5_cohorts` + OpenAPI), `ruff` + `mypy` clean |
| **4** | `TSK-014` Recommendations & Experiment Lab (`/experiments`) | **DONE (Backend)** | `46395e4` — `5/5 pytest` (`test_sprint5_experiments` + OpenAPI), `ruff` + `mypy` clean |
| **5** | `TSK-015` Weekly 6h Planner (`/planner`) & Portable Reports (`/reports`) | **DONE (Backend)** | `5/5 pytest` (`test_sprint5_planner_and_reports` + OpenAPI), `ruff` + `mypy` (`70 files`) clean |
| **6** | Sprint 5 Frontend UI (`/compare`, `/experiments`, `/planner`, `/reports`, Nav Promotion) | **DONE** | `13/13 Vitest`, `next lint`, `tsc --noEmit`, `next build` (`14/14 routes`) clean |
| **7** | 1,000-Publication Scale Benchmark (`NFR-006`, `NFR-011`), Regression & E2E | **DONE** | `EVD-004` (`82.97ms`/`109.91ms` p95), `47/47 pytest`, `5/5 Playwright`, `0` Axe violations |
| **8** | Sprint 5 Docs, Traceability, `validate_docs.py` & `v0.5.0` Release | **IN_PROGRESS** | Authoring `docs/implementation/sprint-05/*`, updating traceability/CHANGELOG & validating |

**Active Work:** Pushing Benchmark, Regression & Playwright E2E evidence checkpoint, then completing Sprint 5 documentation & `v0.5.0` release gate.  
**Current Blockers:** None.  
