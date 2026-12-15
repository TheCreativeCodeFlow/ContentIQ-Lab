# ContentIQ Lab — Roadmap, Backlog, Test Strategy & Demo Script

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Status:** Draft for Review (Pre-Implementation)  
**Purpose:** Define the dependency-ordered engineering backlog, milestone release gates, comprehensive test strategy, and interview/review demo script.  
**Dependencies:** [03-Requirements.md](./03-Requirements.md), [04-Modules.md](./04-Modules.md), [decisions.md](./decisions.md), [traceability.csv](./traceability.csv)  

---

## 1. Planning Hypothesis & Assumptions (`BRIEF-01`)

- **11-Week Planning Hypothesis (`[PLANNING HYPOTHESIS]`):** Assuming a single final-year B.Tech CSE developer contributing ~10–14 engineering hours/week alongside placements and GATE prep (`CLM-001`), an **11-week** schedule across 5 two-to-three-week sprints is treated as a planning hypothesis—NOT a fixed guarantee (`CLM-033` hardware & `whisper.cpp` calibration may shift Sprint 2/3 estimates).
- **Milestones (`CLM-004`):**
  - **M1 (Weeks 1–3) — First Technical Milestone:** Foundation, Creator Profile, Time Tracking (`FR-003`), Content Library, non-destructive `.mp4`/`.mov` ingestion (`FR-004`), FFmpeg technical observations (`FR-005`), click-to-seek Video Review UI (`FR-006`), local cascade delete.
  - **M2 (Weeks 4–8) — Complete 5-Capability MVP:** Local Whisper (`EN`/`HI`/`Hinglish`) + editable script (`FR-008`–`FR-009`), opening hook analysis & suggestions (`FR-010`), CSV/manual import & dedup (`FR-012`–`FR-013`), goal-specific ECharts (`FR-014`), same-age cohort comparator (`FR-015`), recommendation -> experiment -> outcome loop with `inconclusive` (`FR-016`–`FR-017`), weekly 6h planner & reports (`FR-018`–`FR-019`).
  - **M3 (Weeks 9–11) — Depth & Local Grounded Assistant:** Audience comment classifier (`FR-021`), `pgvector` retrieval + Ollama numeric-verified assistant (`FR-022`).
  - **M4 (Post-Week 11 / Conditional):** Optional OAuth sync (`FR-023`) + leakage-free forecasting (`FR-024`, gated OFF until provisional `>= 30` `content_group_id` heuristic `[PROPOSED HEURISTIC]` and walk-forward CV beat baseline MAE).

---

## 2. Dependency-Ordered Engineering Backlog

| Task ID | Title | Milestone | Depends On | Effort (Hrs) | Primary Requirements |
|---|---|---|---|---|---|
| **TSK-001** | Environment diagnostic script (verify MacBook RAM, `ffmpeg -buildconf`, `postgresql@16`) | M1 (Sprint 1) | None | 2–3h | `CLM-033`, `CLM-022` |
| **TSK-002** | Repo scaffolding (`apps/web`, `apps/api`, `pytest`, `alembic`, lint/typecheck) | M1 (Sprint 1) | TSK-001 | 3–4h | `NFR-009` |
| **TSK-003** | PostgreSQL schema + Alembic initial migration (`creator_profiles`, `projects`, `edits`, `time_logs`, `jobs`, `observations`) | M1 (Sprint 1) | TSK-002 | 4–5h | `FR-001`–`FR-005` |
| **TSK-004** | FastAPI core, `127.0.0.1` Origin/Host guard, `/health`, `/profile` | M1 (Sprint 1) | TSK-003 | 3–4h | `FR-001`, `NFR-002` |
| **TSK-005** | Project, EditVersion, TimeLog & Media SHA-256 non-destructive ingest + HTTP byte-range stream | M1 (Sprint 1) | TSK-003, TSK-004 | 5–6h | `FR-002`–`FR-004`, `NFR-003` |
| **TSK-006** | Postgres `SKIP LOCKED` worker + FFmpeg pipeline (`silencedetect`, `blackdetect`, `ebur128`, `scdet`) + cancel/retry | M1 (Sprint 2) | TSK-005 | 6–8h | `FR-005`, `FR-007`, `NFR-004` |
| **TSK-007** | Next.js M1 UI: Onboarding, Dashboard skeleton, Library, Video Studio with click-to-seek & Time Log | M1 (Sprint 2) | TSK-004, TSK-006 | 8–10h | `FR-001`–`FR-006`, `NFR-008` |
| **TSK-008** | Cascade Delete (dry-run + typed confirmation) & M1 privacy/E2E verification | M1 (Sprint 2) | TSK-005, TSK-007 | 3–4h | `FR-020`, `NFR-001` |
| **TSK-009** | `whisper.cpp` Metal benchmark & WAV extraction worker (`en`/`hi`/`hinglish`) | M2 (Sprint 3) | TSK-006 | 6–8h | `FR-008`, `NFR-005` |
| **TSK-010** | Transcript segment editor UI (`raw_asr_text` vs `edited_text`) + Hook Analyzer (`MOD-05`) | M2 (Sprint 3) | TSK-009 | 6–8h | `FR-009`, `FR-010` |
| **TSK-011** | Publications + Manual Snapshot + CSV validator/importer (Canonical/YT/Meta) + dedup/supersede | M2 (Sprint 4) | TSK-003 | 7–9h | `FR-011`–`FR-013` |
| **TSK-012** | Deterministic KPI engine (`MOD-07`) + Apache ECharts views + accessible data tables | M2 (Sprint 4) | TSK-011 | 6–8h | `FR-014`, `NFR-008`, `NFR-011` |
| **TSK-013** | Same-age Cohort Comparator (`MOD-08`) with Inclusion/Exclusion ledger & confounder alerts | M2 (Sprint 4) | TSK-012 | 5–6h | `FR-015` |
| **TSK-014** | Recommendation decision log + Experiment lifecycle + `inconclusive` evaluator (`MOD-09`) | M2 (Sprint 5) | TSK-010, TSK-013 | 6–8h | `FR-016`, `FR-017` |
| **TSK-015** | Weekly 6h Planner (`MOD-10`) + Markdown/JSON reports + Isolated Demo Sandbox loader | M2 (Sprint 5) | TSK-014 | 5–7h | `FR-018`, `FR-019` |
| **TSK-016** | Full M2 regression, Playwright E2E, `axe` accessibility & OpenAPI parity suite | M2 (Sprint 5) | TSK-015 | 5–6h | `NFR-001`–`NFR-011` |
| **TSK-017** | Comment classifier (`abstain_low_confidence`), `pgvector` embeddings & Ollama grounded Q&A | M3 (Sprint 6) | TSK-016 | 10–14h | `FR-021`, `FR-022`, `NFR-012` |
| **TSK-018** | Optional M4 OAuth sync (YT Analytics + IG Graph Pro) & Gated Forecaster (`GroupTimeSeriesSplit`) | M4 (Deferred) | TSK-017 + >=30 posts | 14–18h | `FR-023`, `FR-024` |

---

## 3. Recommended First Development Sprint (Sprint 1: Weeks 1–2)

**Sprint 1 Goal:** Deliver a working local vertical slice for **M1 Foundation & Video Technical Core** (`TSK-001` to `TSK-005`, optionally starting `TSK-006`), verifying hardware capacity before committing to heavy ML models.
- **Included Tasks:** `TSK-001`, `TSK-002`, `TSK-003`, `TSK-004`, `TSK-005`.
- **Definition of Done for Sprint 1:**
  1. Hardware & binary check (`TSK-001`) recorded in `docs/evidence/checks/` (`MacBook Air` RAM, `ffmpeg` codecs/license).
  2. `alembic upgrade head` and `alembic downgrade -1` pass cleanly on local PostgreSQL.
  3. Creator can create a project + edit `v1`, log `1.5h` production time, register a real DaVinci `.mov`/`.mp4` export, stream it over `127.0.0.1`, and pass `pytest` checks verifying zero `file_sha256` modification (`TST-PRIV-001`) and `Origin` guard (`TST-PRIV-004`).

---

## 4. Release Gates

- **Gate M1 (First Technical Milestone):** `TST-UNIT-001`, `TST-INT-001`..`004`, `TST-PRIV-001`, `TST-PRIV-004`, `TST-E2E-001` all pass; FFmpeg latency measured on target MacBook Air.
- **Gate M2 (Complete 5-Capability MVP):** All M1 tests + `TST-UNIT-002`..`005`, `TST-INT-005`..`009`, `TST-E2E-002`..`004`, `TST-A11Y-001`, `TST-PRIV-002`..`003`, `TST-ML-001`..`002` pass; worked example arithmetic (`CLM-007`) verified against API outputs; zero outbound network traffic during offline test.
- **Gate M3 (Insights & Assistant):** `TST-ML-003`..`004` pass (numeric verifier blocks ungrounded LLM outputs; worker sequential ML lock `NFR-012` verified).
- **Gate M4 (Conditional Automation):** `FR-024` forecasting gate (provisional `>= 30` `content_group_id` projects `[PROPOSED HEURISTIC]`, chronological `GroupTimeSeriesSplit` beats trailing median MAE by `>= 10%`) passes; OAuth verified on authorized creator accounts.

---

## 5. Comprehensive Test Strategy & Fixture Matrix

| Test Category | Test IDs | Fixtures & Inputs | Expected Results & Acceptance Criteria |
|---|---|---|---|
| **Unit** | `TST-UNIT-001`..`005` | `examples/expected-calculations.json`, cross-post edit fixture, zero/null/loop edge inputs | Exact KPI values (`7.5%`, `1.2%`, `60.0%`, `0.5%`, `6.0`); cross-post hours = `2.0h`; `>100%` loop unclamped; zero denominator returns `null`. |
| **Integration** | `TST-INT-001`..`013` | Synthetic 30s `.mov` with injected `1s` silence + `0.3s` black frame + 2 cuts; `examples/valid-import.csv`; `examples/invalid-import.csv` | FFmpeg timestamps within `+/- 150ms`; job cancel kills child PID <3s; CSV rejects invalid rows & deduplicates re-imports (`0` dupes); cohort ledger covers 100% of archive. |
| **End-to-End (Playwright)** | `TST-E2E-001`..`004` | Local browser on `127.0.0.1:3000` with demo fixture | Clicking `14.2s` observation seeks `<video>.currentTime` to `14.2 +/- 0.1s`; planner shows amber warning above `6.0h`; insufficient-cohort view renders empty/ledger state clearly. |
| **Accessibility** | `TST-A11Y-001` | Playwright + `@axe-core/playwright` across all M1/M2 routes | 0 critical/serious WCAG 2.1 AA violations; keyboard-only navigation (`Tab`, `Space`, `J`/`L`) works; ECharts accompanied by accessible `<table>`. |
| **Privacy & Security** | `TST-PRIV-001`..`004` | Original `.mov` SHA-256 check; network monitor during offline M1–M2 run; untrusted `Origin: https://evil.example` request | Original file `file_sha256` & `mtime` unchanged; 0 outbound sockets opened during M1–M2 pipeline; `403 ORIGIN_FORBIDDEN` returned; cascade delete leaves 0 rows/derived files. |
| **Regression & Contract** | `TST-UNIT-005` | `docs/openapi.yaml` vs FastAPI generated `/openapi.json` | Zero schema drift between documented contract and implemented API. |
| **ML / Signal Eval** | `TST-ML-001`..`005` | 10 EN/HI/Hinglish clips (`TST-ML-001`); 20 synthetic comments (`TST-ML-003`); M3 numeric-hallucination trap (`TST-ML-004`); chronological split fixture (`TST-ML-005`) | Hinglish WER baseline logged; low-confidence comments return `abstain_low_confidence`; hallucinated LLM number rejected; M4 gate blocks leakage. |

---

## 6. Interview / Project Review Demo Script (5 Minutes)

1. **[0:00–0:45] Problem & Architecture:** Show local `127.0.0.1` workspace (`Personal` vs `Demo Sandbox` isolation), pointing out `BRIEF-01` constraints (MacBook Air privacy, 6h/week GATE/placement time cap, zero cloud SaaS fees).
2. **[0:45–1:45] Capability 1 + Time Tracking (M1):** Open `Local RAG CLI Demo (v1)` (1.5h logged), show original `.mov` SHA-256 lock, click the `00:14.2 black_frame` and `00:00.0–00:00.8 pause` observations to demonstrate instant `<video>` seek.
3. **[1:45–2:30] Capability 2 (M2):** Switch to `Script & Hooks` tab, show Hinglish Whisper transcript with preserved `raw_asr_text` diff vs creator correction, and show the `0–3s` `delayed_intro` diagnosis + grounded alternative hooks.
4. **[2:30–3:30] Capabilities 3 & 4 (M2):** Upload `valid-import.csv` (and re-upload to show idempotent `0 duplicates`), show YouTube vs Instagram separate metric regimes, open `48h` Cohort Comparator showing `60.0%` avg watch, `6.0 followers/hr` (without cross-post hour double-counting), and the **Inclusion/Exclusion Ledger**.
5. **[3:30–4:30] Capability 5 & Planner (M2):** Show `EXP-01` linking `v1 -> v2` actual edits, uncertainty note, and `INCONCLUSIVE` badge (`N=1` pair), then show the **6h Weekly Planner** flagging an overrun before printing a clean Markdown report.
6. **[4:30–5:00] Engineering Defense:** Briefly note why Redis/Celery (`CLM-035`) and Forecasting (`CLM-028`) are intentionally deferred/gated until evidence justifies them.
