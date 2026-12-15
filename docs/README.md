# ContentIQ Lab — Documentation Package Index

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Status:** Complete Pre-Implementation Package (Pending Hardware & Live Export Checks)  
**Purpose:** Master reading order, milestone boundaries, evidence summary, and open blockers for ContentIQ Lab.  
**Dependencies:** [PROGRESS.md](./PROGRESS.md), [validation.md](./validation.md)  

> **Workspace Starting State (`2026-12-15`):** Initialized inside `/Users/rahulseervi/Documents/GitHub/ContentIQ-Lab` (empty Git repository on `main`, zero prior files or commits `[CLM-006]`). Only `BRIEF-01` was supplied; no longer CreatorIQ Lab proposal was present.

---

## 1. Recommended Reading Order

1. **Evidence & Research Base**
   - [evidence/research-review.md](./evidence/research-review.md) — Search log, Instagram/YouTube API reality, Hinglish ASR & data-leakage literature, and competitor comparison.
   - [evidence/sources.csv](./evidence/sources.csv) — Authoritative primary sources, DOIs, and access dates (`SRC-001`–`SRC-030`).
   - [evidence/claims.csv](./evidence/claims.csv) — Traceable factual claims (`CLM-001`–`CLM-038`) with verification status.
2. **Product & Requirements**
   - [01-PRD.md](./01-PRD.md) — Personal vs market hypotheses, JTBD, MoSCoW scope, competitor matrix, and interview plan.
   - [02-SRS.md](./02-SRS.md) — System boundaries, local single-user access rules, auth triggers, business rules, and state transitions.
   - [03-Requirements.md](./03-Requirements.md) — Stable `FR-001`–`FR-024` and `NFR-001`–`NFR-012` with acceptance criteria and test IDs.
   - [traceability.csv](./traceability.csv) — End-to-end mapping from origin to module, UI, API, schema, milestone, and test ID.
3. **Design, Data & Contracts**
   - [04-Modules.md](./04-Modules.md) — Module ownership (`MOD-01`–`MOD-12`), failure modes, cold-start rules, and minimum evidence thresholds.
   - [05-User-Journeys.md](./05-User-Journeys.md) — Step-by-step workflows and Mermaid flows including cancel, duplicate import, retry, and deletion.
   - [06-Architecture.md](./06-Architecture.md) — C4/component/deployment/sequence diagrams, trust boundaries, and stack justifications.
   - [07-Database.md](./07-Database.md) — PostgreSQL ER diagram, constraints, anti-double-counting invariants, and Alembic rollback strategy.
   - [08-API.md](./08-API.md) & [openapi.yaml](./openapi.yaml) — Versioned OpenAPI 3.1 REST contracts, error envelope, and idempotency rules.
   - [09-UX.md](./09-UX.md) — Navigation, wireframes, click-to-seek, calculation transparency, WCAG 2.1 AA accessibility, and empty/insufficient states.
4. **AI/ML, Evaluation & Execution**
   - [10-AI-ML.md](./10-AI-ML.md) — Deterministic signal processing vs Whisper ASR vs M3 Ollama grounded assistant vs M4 gated forecasting.
   - [11-Data-and-Evaluation.md](./11-Data-and-Evaluation.md) — Platform metric availability matrix, KPI formulas, edge cases, and reproducible capability evals.
   - [12-Roadmap-and-Testing.md](./12-Roadmap-and-Testing.md) — 11-week planning hypothesis, dependency-ordered backlog, Sprint 1, test suite, and 5-minute demo script.
   - [decisions.md](./decisions.md) — Architecture Decision Records (`ADR-001`–`ADR-008`) and Privacy/Risk Register (`RSK-001`–`RSK-010`).
5. **Synthetic Fixtures & Validation**
   - [examples/worked-example.md](./examples/worked-example.md), [examples/valid-import.csv](./examples/valid-import.csv), [examples/invalid-import.csv](./examples/invalid-import.csv), [examples/expected-calculations.json](./examples/expected-calculations.json).
   - [validation.md](./validation.md) & [scripts/validate_docs.py](./scripts/validate_docs.py).

---

## 2. Release Boundaries

- **M1 — Foundation & Video Review Core *(First Technical Milestone)*:** Creator profile & weekly budget, **time tracking**, content library, non-destructive `.mp4`/`.mov` ingestion (`SHA-256`), FFmpeg technical observations (`silencedetect`, `blackdetect`, `ebur128`, `scdet`), click-to-seek review UI, cascade delete.
- **M2 — Complete Five-Capability MVP:** Local Whisper transcription (`EN`/`HI`/`Hinglish`) + editable script, opening hook diagnosis & grounded suggestions, validated CSV/manual metric import + deduplication, goal-specific ECharts analytics, same-age cohort comparator with inclusion/exclusion ledger, recommendation -> edit -> experiment evaluation (`inconclusive` enabled), weekly 6h planner & Markdown/JSON reports.
- **M3 — Historical Insights & Local Grounded Assistant:** Comment classifier (with abstention), `pgvector` retrieval, and Ollama explanations strictly verified against deterministic SQL queries.
- **M4 — Live APIs & Gated Forecasting (Deferred / Disabled):** Optional YouTube Analytics & Instagram Graph API OAuth sync; scikit-learn/XGBoost forecasting strictly disabled until provisional `>= 30` `content_group_id` gate (`[PROPOSED HEURISTIC]`) beats baseline MAE under chronological `GroupTimeSeriesSplit`.

---

## 3. Evidence Status & Open Blockers

- **Verified:** Primary Meta/Google API documentation capabilities & 2025 metric deprecations/changes (`SRC-002`–`SRC-005`), FFmpeg filter capabilities/licensing (`SRC-007`), Whisper/Hinglish code-switching & data-leakage peer-reviewed papers (`SRC-008`–`SRC-017`), commercial SaaS comparisons (`SRC-024`–`SRC-028`), and worked-example arithmetic (`CLM-007`).
- **Partially Verified / Unverified Blockers (Must Check in Sprint 1 / Pre-M2):**
  1. **Target MacBook Air Hardware (`CLM-033`):** Hardware specs verified in Sprint 1 (`TSK-001` -> Apple M5, 16 GiB RAM, 186 GiB free disk, macOS 27.2.1, Python 3.14.6, Node v24.16.0, PostgreSQL 16.14); `ffmpeg`/`ffprobe` missing from default PATH and `whisper.cpp` Metal latency remain to be installed/benchmarked.
  2. **Real User CSV Exports (`CLM-013`, `CLM-019`):** Exact YouTube Studio and Meta Business Suite column headers from the creator's own account need inspection before freezing M2 CSV adapter mappings.
  3. **Meta `ig_reels_avg_watch_time` Unit Scale (`CLM-009`) & Live OAuth (`CLM-011`):** Deferred until M4 authorized Professional account payload check.
  4. **Market Hypothesis (`CLM-038`):** Broader student-creator demand remains unverified until 6–8 interviews (`01-PRD §8`) are completed.
