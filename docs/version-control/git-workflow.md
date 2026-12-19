# Git Workflow & Synchronisation Policy

**Repository:** `TheCreativeCodeFlow/ContentIQ-Lab` (`https://github.com/TheCreativeCodeFlow/ContentIQ-Lab.git`)  
**Policy Authority:** [AGENTS.md](../../AGENTS.md)  

## 1. Per-Task Commit & Push Lifecycle

Every completed task (`TSK-*`), bug fix, or documentation update follows this non-negotiable sequence:
1. Review `git status` and `git diff` to confirm scope and exclude sensitive/generated artifacts.
2. Run applicable test suites (`pytest`, `ruff`, `mypy`, `npm run lint/typecheck/test/build`, Playwright, `python3 docs/scripts/validate_docs.py`).
3. Update affected docs and [docs/traceability.csv](../traceability.csv).
4. Stage files and scan `git diff --cached` for secrets, personal media, `.env`, or local DB files.
5. Commit using **Conventional Commits** (`<type>(<scope>): <summary>`) with `Task` and `Req` IDs in the commit body when applicable.
6. Push immediately to `origin` on the active branch; do not batch commits until sprint end.
7. Verify remote reception with `git rev-parse HEAD`, `git fetch origin`, and `git ls-remote origin`.
8. Include the mandatory `GIT AND GITHUB SYNCHRONISATION` block in the task report.

## 2. Synchronisation Register

> Authoritative commit history resides on GitHub (`origin`). This register logs verified milestone and major sync events without creating redundant meta-commits solely to record previous hashes.

| Timestamp (IST) | Phase / Sprint | Task ID | Branch | Commit SHA | Commit Message | Tests | Push & Remote Verify | GitHub URL | Tag |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-15T10:54+05:30 | Phase 1 / Sprint 1 | TSK-001..005 | `main` | `eb7b9fd` | `feat(sprint-01): add ContentIQ Lab docs and M1 foundation slice` | Pytest 12/12, Vitest 2/2, E2E+Axe 1/1, Docs 0 fail | Verified on `origin/main` | `https://github.com/TheCreativeCodeFlow/ContentIQ-Lab/commit/eb7b9fd86d617fea0e3abc17bb3dc2bd223840fe` | — |
| 2026-12-15T10:57+05:30 | Phase 1 / Backup & Gov | Permanent Git Policy | `main` + `develop` | `dfecb04` | `docs(git): persist permanent Git workflow, changelog, and release v0.1.0` | `validate_docs.py` + `pytest` + `git ls-remote` | Verified on `origin` | `https://github.com/TheCreativeCodeFlow/ContentIQ-Lab/commit/dfecb042b84405528942efb5ba2354895772ecd6` | `v0.1.0` |
| 2026-12-19 | Phase 1 / Sprint 2 | TSK-006..008 | `main` | `5ddf436` | `release(v0.2.0): Complete M1 Technical Core` | 25 pytest, 3 vitest, 14/14 synthetic, 2/2 E2E | Verified on `origin/main` | `https://github.com/TheCreativeCodeFlow/ContentIQ-Lab/commit/5ddf436b79d62ae1eeef3b05a38d23072fd46806` | `v0.2.0` |
| 2026-12-19 | Phase 2 / Sprint 3 | TSK-009..010 | `main` | *(See `v0.3.0` tag)* | `release(v0.3.0): Whisper Metal ASR & Hooks` | 33 pytest, 5 vitest, 3/3 E2E | Verified on `origin/main` (S2–S4 backfill audited in Sprint 5) | `https://github.com/TheCreativeCodeFlow/ContentIQ-Lab/releases/tag/v0.3.0` | `v0.3.0` |
| 2026-12-19 | Phase 2 / Sprint 4 | TSK-011..012 | `main` | `44ba280` | `release(v0.4.0): Publications, Dry-Run CSV & Analytics` | 38 pytest, 8 vitest, 4/4 E2E | Verified on `origin/main` (audited in `audit-and-mapping.md`) | `https://github.com/TheCreativeCodeFlow/ContentIQ-Lab/commit/44ba2803b824b977a801d6bce74653d31aaf92b9` | `v0.4.0` |
| 2026-12-19 | Phase 2 / Sprint 5 | Audit & `0005` + Follow-Ups | `feature/tsk-013-cohorts-and-followups` | `3c19862`..`16f9540` | `fix(sprint-05): resolve Sprint 4 follow-ups and apply Alembic 0005 schema` | 41 pytest, 8 vitest, `EVD-001`/`002` | Verified on `origin` (`receipts/01..03`) | `https://github.com/TheCreativeCodeFlow/ContentIQ-Lab/commit/16f954095d792d45c729c39ef70dc786e9afe0dd` | — |
| 2026-12-19 | Phase 2 / Sprint 5 | TSK-013 Backend | `feature/tsk-013-cohorts-and-followups` | `629c159` | `feat(cohorts): implement TSK-013 same-age cohort comparator service and API` | Cohorts + OpenAPI 5/5 | Verified on `origin` (`receipts/01..03`) | `https://github.com/TheCreativeCodeFlow/ContentIQ-Lab/commit/629c159a34e7c5c9195d10cc1cb5a4aca2a7b946` | — |
| 2026-12-19 | Phase 2 / Sprint 5 | TSK-014 Backend | `feature/tsk-013-cohorts-and-followups` | `46395e4` | `feat(experiments): implement TSK-014 rule recommendations and experiment lab API` | Experiments + OpenAPI 5/5, mypy 66 files | Verified on `origin` (`receipts/04-experiments.md`) | `https://github.com/TheCreativeCodeFlow/ContentIQ-Lab/commit/46395e4408053561f91e1f4cbf903f9cf729f58c` | — |
| 2026-12-19 | Phase 2 / Sprint 5 | TSK-015 Backend | `feature/tsk-013-cohorts-and-followups` | `720a827` | `feat(planner-reports): implement TSK-015 weekly planner and portable report exports` | Planner+Reports+OpenAPI 5/5, mypy 70 files | Verified on `origin` (`receipts/05-planner-reports.md`) | `https://github.com/TheCreativeCodeFlow/ContentIQ-Lab/commit/720a8279e9a548644d90a7f79c4171852b433488` | — |
| 2026-12-19 | Phase 2 / Sprint 5 | Sprint 5 UI + Perf + E2E | `feature/tsk-013-cohorts-and-followups` | `74fc3a8`..`faf6ca2` | `test(perf-e2e): verify 1,000-pub NFR-006 scale benchmark, full regression, and E2E a11y` | 47 pytest, 13 vitest, 5/5 E2E (0 Axe), 1000-pub benchmark | Verified on `origin` (`receipts/06..07`) | `https://github.com/TheCreativeCodeFlow/ContentIQ-Lab/commit/faf6ca29528b63cc5f1c5b6a49570499f7987696` | `v0.5.0` (release tag queued) |
