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
| 2026-12-15T10:57+05:30 | Phase 1 / Backup & Gov | Permanent Git Policy | `main` + `develop` | *(Current release commit — see completion report)* | `docs(git): persist permanent Git workflow, changelog, and release v0.1.0` | `validate_docs.py` + `pytest` + `git ls-remote` | Verified in completion report | `https://github.com/TheCreativeCodeFlow/ContentIQ-Lab` | `v0.1.0` |
